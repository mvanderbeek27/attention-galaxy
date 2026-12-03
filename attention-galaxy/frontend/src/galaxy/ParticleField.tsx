import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  Group,
  Points,
  ShaderMaterial,
} from 'three'
import { useFeed } from '../net/hooks'
import { K_MAX } from '../net/types'
import { nowSec } from './runtime'
import { PARTICLE_FRAG, PARTICLE_VERT } from './shaders'
import { STAR_SPRITES } from './sprites'
import { sharedUniforms } from './uniforms'

export const CAPACITY = 50_000
const EMPTY_SLOT = -1e9
const JITTER_SIGMA = 6
// Dust (unassigned items): a short hop from the gate, scattered wide.
const DUST_DIST_MIN = 25
const DUST_DIST_SPAN = 20
const DUST_SCATTER_SIGMA = 16
const BATCH_SPREAD_S = 0.2 // spread a batch over its 200 ms window so arrivals are not clumped
/** Trail ghosts drawn behind each flying topic dot: [lag in seconds, alpha factor]. */
const TRAIL: [number, number][] = [
  [0.045, 0.45],
  [0.09, 0.28],
  [0.14, 0.16],
  [0.2, 0.08],
]

function particleMaterial(lag: number, trail: number): ShaderMaterial {
  return new ShaderMaterial({
    // Shared uniform objects by reference; uLag and uTrail are this pass's own.
    uniforms: { ...sharedUniforms, uSprite: { value: STAR_SPRITES }, uLag: { value: lag }, uTrail: { value: trail } },
    vertexShader: PARTICLE_VERT,
    fragmentShader: PARTICLE_FRAG,
    transparent: true,
    depthWrite: false,
    blending: AdditiveBlending,
  })
}

function gaussian(): number {
  // Box-Muller
  const u = 1 - Math.random()
  const v = Math.random()
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v)
}

/**
 * All particles: one THREE.Points over a ring buffer. Each particle's position
 * is computed in the vertex shader from its spawn time, gate and cluster, so
 * the CPU only writes four numbers per new item.
 */
export function ParticleField() {
  const feed = useFeed()

  const { group, geometry, meta, jitter, state } = useMemo(() => {
    const geometry = new BufferGeometry()
    // `position` only exists so three.js knows the vertex count; the shader ignores it.
    geometry.setAttribute('position', new BufferAttribute(new Float32Array(CAPACITY * 3), 3))
    const metaArr = new Float32Array(CAPACITY * 3)
    for (let i = 0; i < CAPACITY; i++) metaArr[i * 3] = EMPTY_SLOT
    const metaAttr = new BufferAttribute(metaArr, 3)
    const jitterAttr = new BufferAttribute(new Float32Array(CAPACITY * 3), 3)
    geometry.setAttribute('aMeta', metaAttr)
    geometry.setAttribute('aJitter', jitterAttr)
    // One main pass plus a few trail passes over the same buffers. Each trail pass still runs
    // the vertex shader for every slot (about 5x the vertex work in all), but drops dots that
    // are not in flight at its top, so it adds almost no fragment work. Measured on the Iris Xe:
    // effects plus trails cost about 3% of a core at the 30 fps cap.
    const grp = new Group()
    const passes = [new Points(geometry, particleMaterial(0, 0))] // main pass: no lag, not a trail
    for (const [lag, alpha] of TRAIL) passes.push(new Points(geometry, particleMaterial(lag, alpha)))
    for (const pts of passes) {
      pts.frustumCulled = false // positions come from the shader
      grp.add(pts)
    }
    return {
      group: grp,
      geometry,
      meta: metaAttr,
      jitter: jitterAttr,
      state: { head: 0, pending: 0 },
    }
  }, [])

  useEffect(() => {
    return feed.reset.on(() => {
      for (let i = 0; i < CAPACITY; i++) meta.array[i * 3] = EMPTY_SLOT
      state.head = 0
      state.pending = CAPACITY
    })
  }, [feed, state, meta])

  useEffect(() => {
    return feed.items.on((msg) => {
      const n = msg.items.length
      const base = nowSec() - (msg.age_s ?? 0)
      for (let i = 0; i < n; i++) {
        const it = msg.items[i]
        const dust = it.c === -1
        if (!dust && !(it.c >= 0 && it.c < K_MAX)) continue
        const slot = state.head
        state.head = (slot + 1) % CAPACITY
        state.pending = Math.min(CAPACITY, state.pending + 1)
        const m = slot * 3
        meta.array[m] = base + (i / n) * BATCH_SPREAD_S
        meta.array[m + 1] = it.src === 'w' ? 1 : 0
        meta.array[m + 2] = it.c // -1 = dust
        if (dust) {
          jitter.array[m] = DUST_DIST_MIN + Math.random() * DUST_DIST_SPAN
          jitter.array[m + 1] = gaussian() * DUST_SCATTER_SIGMA
          jitter.array[m + 2] = gaussian() * DUST_SCATTER_SIGMA
        } else {
          jitter.array[m] = gaussian() * JITTER_SIGMA
          jitter.array[m + 1] = gaussian() * JITTER_SIGMA
          jitter.array[m + 2] = gaussian() * JITTER_SIGMA
        }
      }
    })
  }, [feed, state, meta, jitter])

  useFrame(() => {
    const count = state.pending
    if (count === 0) return
    state.pending = 0
    const start = (state.head - count + CAPACITY) % CAPACITY
    for (const attr of [meta, jitter]) {
      attr.clearUpdateRanges()
      if (start + count <= CAPACITY) {
        attr.addUpdateRange(start * 3, count * 3)
      } else {
        const first = CAPACITY - start
        attr.addUpdateRange(start * 3, first * 3)
        attr.addUpdateRange(0, (count - first) * 3)
      }
      attr.needsUpdate = true
    }
  })

  useEffect(
    () => () => {
      geometry.dispose() // shared by every pass
      for (const p of group.children as Points[]) (p.material as ShaderMaterial).dispose()
    },
    [group, geometry],
  )

  return <primitive object={group} />
}
