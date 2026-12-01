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
import { topicAngle, topicColor, topicShape } from './topicStyle'
import { sharedUniforms } from './uniforms'

const tmp = new Color()

/**
 * One faint galaxy per cluster, sized by cluster size. Each slot has its own colour, shape and
 * angle (see topicStyle.ts). The source mix lives in the detail panel.
 */
export function ClusterGlows({
  clusters,
  selected,
}: {
  clusters: WireCluster[]
  selected: number
}) {
  const { points, position, radius, boost, alpha, birth } = useMemo(() => {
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
    return { points: pts, position: pos, radius: rad, boost: bst, alpha: alp, birth: brt }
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
    for (let i = 0; i < K_MAX; i++) boost.array[i] = i === selected ? 2.2 : 1
    boost.needsUpdate = true
  }, [selected, boost])

  useFrame(() => {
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
