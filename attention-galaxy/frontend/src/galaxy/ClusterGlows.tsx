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
import { sharedUniforms } from './uniforms'

const BLUE = new Color('#4aa3ff')
const AMBER = new Color('#f5b041')
const tmp = new Color()

/** One faint glow per cluster, sized by cluster size and tinted by source mix. */
export function ClusterGlows({
  clusters,
  selected,
}: {
  clusters: WireCluster[]
  selected: number
}) {
  const { points, position, radius, color, boost, alpha, birth } = useMemo(() => {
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
    geometry.setAttribute('aBoost', bst)
    geometry.setAttribute('aAlpha', alp)
    geometry.setAttribute('aBirth', brt)
    const material = new ShaderMaterial({
      uniforms: {
        uScale: sharedUniforms.uScale,
        uTime: sharedUniforms.uTime,
        uReduced: sharedUniforms.uReduced,
      },
      vertexShader: GLOW_VERT,
      fragmentShader: GLOW_FRAG,
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
    })
    const pts = new Points(geometry, material)
    pts.frustumCulled = false
    return { points: pts, position: pos, radius: rad, color: col, boost: bst, alpha: alp, birth: brt }
  }, [])

  // Size and colour change once per snapshot (every 2 s), not per frame.
  useEffect(() => {
    for (const c of clusters) {
      if (c.c < 0 || c.c >= K_MAX) continue
      radius.array[c.c] = glowRadius(c.size)
      tmp.copy(AMBER).lerp(BLUE, Math.min(1, Math.max(0, c.mix.b)))
      color.array[c.c * 3] = tmp.r
      color.array[c.c * 3 + 1] = tmp.g
      color.array[c.c * 3 + 2] = tmp.b
    }
    radius.needsUpdate = true
    color.needsUpdate = true
  }, [clusters, radius, color])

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
