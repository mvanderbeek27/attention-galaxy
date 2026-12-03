import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  Color,
  Points,
  ShaderMaterial,
} from 'three'
import { K_MAX } from '../net/types'
import type { WireCluster } from '../net/types'
import { glowRadius, runtime } from './runtime'
import { GLOW_FRAG, GLOW_VERT } from './shaders'
import { GALAXY_SPRITES } from './sprites'
import { SHAPE_SPIN, topicAngle, topicColor, topicShape } from './topicStyle'
import { sharedUniforms } from './uniforms'

const tmp = new Color()
const TWO_PI = 2 * Math.PI
const BASE_TURNS_PER_S = 1 / 210
const MAX_TURNS_PER_S = 1 / 40
const SPEED_EASE_S = 4
const BUSY_RATE = 10
const shapeSpin = Float32Array.from({ length: K_MAX }, (_, i) => SHAPE_SPIN[topicShape(i)])

/**
 * One faint galaxy per cluster, sized by cluster size. Each slot has its own colour, shape and
 * angle (see topicStyle.ts), and turns slowly, faster the more items per minute its topic gets. The source mix lives in the detail panel.
 */
export function ClusterGlows({
  clusters,
  selected,
}: {
  clusters: WireCluster[]
  selected: number
}) {
  const { points, position, radius, boost, alpha, birth, spin, theta, speed, goalSpeed } = useMemo(() => {
    const geometry = new BufferGeometry()
    const pos = new BufferAttribute(new Float32Array(K_MAX * 3), 3)
    const rad = new BufferAttribute(new Float32Array(K_MAX).fill(0.01), 1)
    const col = new BufferAttribute(new Float32Array(K_MAX * 3), 3)
    const bst = new BufferAttribute(new Float32Array(K_MAX).fill(1), 1)
    geometry.setAttribute('position', pos)
    geometry.setAttribute('aRadius', rad)
    geometry.setAttribute('aColor', col)
    const alp = new BufferAttribute(new Float32Array(K_MAX), 1)
    const brt = new BufferAttribute(new Float32Array(K_MAX).fill(-1e9), 1)
    // Fixed per slot, so they're written once here and never change.
    const shp = new BufferAttribute(new Float32Array(K_MAX * 2), 2)
    for (let i = 0; i < K_MAX; i++) {
      shp.array[i * 2] = topicShape(i)
      shp.array[i * 2 + 1] = topicAngle(i)
      // The glows keep the sRGB-to-linear conversion on purpose: the deeper haze is the tuned look.
      tmp.set(topicColor(i))
      col.array[i * 3] = tmp.r
      col.array[i * 3 + 1] = tmp.g
      col.array[i * 3 + 2] = tmp.b
    }
    geometry.setAttribute('aShape', shp)
    geometry.setAttribute('aBoost', bst)
    geometry.setAttribute('aAlpha', alp)
    geometry.setAttribute('aBirth', brt)
    const spn = new BufferAttribute(new Float32Array(K_MAX), 1)
    geometry.setAttribute('aSpin', spn)
    const material = new ShaderMaterial({
      uniforms: {
        uScale: sharedUniforms.uScale,
        uTime: sharedUniforms.uTime,
        uReduced: sharedUniforms.uReduced,
        uGalaxy: { value: GALAXY_SPRITES },
      },
      vertexShader: GLOW_VERT,
      fragmentShader: GLOW_FRAG,
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
    })
    const pts = new Points(geometry, material)
    pts.frustumCulled = false
    return {
      points: pts,
      position: pos,
      radius: rad,
      boost: bst,
      alpha: alp,
      birth: brt,
      spin: spn,
      theta: new Float32Array(K_MAX),
      speed: new Float32Array(K_MAX).fill(BASE_TURNS_PER_S),
      goalSpeed: new Float32Array(K_MAX).fill(BASE_TURNS_PER_S),
    }
  }, [])

  // Size changes once per snapshot (every 2 s), not per frame.
  useEffect(() => {
    for (const c of clusters) {
      if (c.c < 0 || c.c >= K_MAX) continue
      radius.array[c.c] = glowRadius(c.size)
    }
    radius.needsUpdate = true
  }, [clusters, radius])

  useEffect(() => {
    goalSpeed.fill(BASE_TURNS_PER_S)
    let busiest = 0
    for (const c of clusters) busiest = Math.max(busiest, c.rate)
    const activity = busiest > 0 ? 1 - Math.exp(-busiest / BUSY_RATE) : 0
    for (const c of clusters) {
      if (c.c < 0 || c.c >= K_MAX || !(busiest > 0)) continue
      const share = Math.pow(Math.max(c.rate, 0) / busiest, 0.7)
      goalSpeed[c.c] = BASE_TURNS_PER_S + (MAX_TURNS_PER_S - BASE_TURNS_PER_S) * share * activity
    }
  }, [clusters, goalSpeed])

  useEffect(() => {
    for (let i = 0; i < K_MAX; i++) boost.array[i] = i === selected ? 2.2 : 1
    boost.needsUpdate = true
  }, [selected, boost])

  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.1)
    const ease = 1 - Math.exp(-dt / SPEED_EASE_S)
    for (let i = 0; i < K_MAX; i++) {
      speed[i] += (goalSpeed[i] - speed[i]) * ease
      if (!runtime.reducedMotion) theta[i] = (theta[i] + TWO_PI * speed[i] * shapeSpin[i] * dt) % TWO_PI
      spin.array[i] = runtime.reducedMotion ? 0 : theta[i]
    }
    spin.needsUpdate = true
    position.array.set(runtime.curPos)
    position.needsUpdate = true
    alpha.array.set(runtime.slotAlpha)
    alpha.needsUpdate = true
    birth.array.set(runtime.slotBirth)
    birth.needsUpdate = true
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
