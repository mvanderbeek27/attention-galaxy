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
import { CLUSTER_COUNT } from '../net/types'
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
  const { points, position, radius, color, boost } = useMemo(() => {
    const geometry = new BufferGeometry()
    const pos = new BufferAttribute(new Float32Array(CLUSTER_COUNT * 3), 3)
    const rad = new BufferAttribute(new Float32Array(CLUSTER_COUNT).fill(0.01), 1)
    const col = new BufferAttribute(new Float32Array(CLUSTER_COUNT * 3), 3)
    const bst = new BufferAttribute(new Float32Array(CLUSTER_COUNT).fill(1), 1)
    geometry.setAttribute('position', pos)
    geometry.setAttribute('aRadius', rad)
    geometry.setAttribute('aColor', col)
    geometry.setAttribute('aBoost', bst)
    const material = new ShaderMaterial({
      uniforms: { uScale: sharedUniforms.uScale },
      vertexShader: GLOW_VERT,
      fragmentShader: GLOW_FRAG,
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
    })
    const pts = new Points(geometry, material)
    pts.frustumCulled = false
    return { points: pts, position: pos, radius: rad, color: col, boost: bst }
  }, [])

  // Size and colour change once per snapshot (every 2 s), not per frame.
  useEffect(() => {
    for (const c of clusters) {
      if (c.c < 0 || c.c >= CLUSTER_COUNT) continue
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
    for (let i = 0; i < CLUSTER_COUNT; i++) boost.array[i] = i === selected ? 2.2 : 1
    boost.needsUpdate = true
  }, [selected, boost])

  useFrame(() => {
    position.array.set(runtime.curPos)
    position.needsUpdate = true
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
