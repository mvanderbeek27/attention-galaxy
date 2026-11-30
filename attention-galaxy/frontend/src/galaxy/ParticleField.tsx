import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  Points,
  ShaderMaterial,
} from 'three'
import { useFeed } from '../net/hooks'
import { K_MAX } from '../net/types'
import { nowSec } from './runtime'
import { PARTICLE_FRAG, PARTICLE_VERT } from './shaders'
import { sharedUniforms } from './uniforms'

export const CAPACITY = 50_000
const JITTER_SIGMA = 6
// Dust (unassigned items): a short hop from the gate, scattered wide.
const DUST_DIST_MIN = 25
const DUST_DIST_SPAN = 20
const DUST_SCATTER_SIGMA = 16
const BATCH_SPREAD_S = 0.2 // spread a batch over its 200 ms window so arrivals are not clumped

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

  const { points, meta, jitter, state } = useMemo(() => {
    const geometry = new BufferGeometry()
    // `position` only exists so three.js knows the vertex count; the shader ignores it.
    geometry.setAttribute('position', new BufferAttribute(new Float32Array(CAPACITY * 3), 3))
    const metaArr = new Float32Array(CAPACITY * 3)
    for (let i = 0; i < CAPACITY; i++) metaArr[i * 3] = -1 // empty slot
    const metaAttr = new BufferAttribute(metaArr, 3)
    const jitterAttr = new BufferAttribute(new Float32Array(CAPACITY * 3), 3)
    geometry.setAttribute('aMeta', metaAttr)
    geometry.setAttribute('aJitter', jitterAttr)
    const material = new ShaderMaterial({
      uniforms: { ...sharedUniforms },
      vertexShader: PARTICLE_VERT,
      fragmentShader: PARTICLE_FRAG,
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
    })
    const pts = new Points(geometry, material)
    pts.frustumCulled = false // positions come from the shader
    return {
      points: pts,
      meta: metaAttr,
      jitter: jitterAttr,
      state: { head: 0, pending: 0 },
    }
  }, [])

  useEffect(() => {
    return feed.items.on((msg) => {
      const n = msg.items.length
      const base = nowSec()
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
      points.geometry.dispose()
      ;(points.material as ShaderMaterial).dispose()
    },
    [points],
  )

  return <primitive object={points} />
}
