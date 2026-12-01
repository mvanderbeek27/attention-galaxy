import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import { AdditiveBlending, BufferAttribute, BufferGeometry, Color, LinearSRGBColorSpace, Points, ShaderMaterial, Vector3 } from 'three'
import { glowRadius, runtime } from './runtime'
import { MARKER_FRAG, MARKER_VERT } from './shaders'
import { sharedUniforms } from './uniforms'

export type MarkerMode = 'select' | 'spike' | 'gateRound' | 'gateDiamond'
const MODE_CODE: Record<MarkerMode, number> = { select: 0, spike: 1, gateRound: 2, gateDiamond: 3 }

interface Props {
  mode: MarkerMode
  color: string
  /** Follow a cluster (index, or -1 to hide; the spike marker follows runtime.spiking)... */
  clusterId?: number
  /** ...or sit at a fixed world position. */
  fixed?: Vector3
  /** World size in units when fixed; clusters use their glow radius. */
  size?: number
}

/**
 * One ring-shaped marker drawn as a single point: selection ring, spike pulse,
 * or a gate glyph. Shapes differ per mode so none relies on colour alone.
 */
export function Marker({ mode, color, clusterId, fixed, size = 16 }: Props) {
  const { points, position, material } = useMemo(() => {
    const geometry = new BufferGeometry()
    const pos = new BufferAttribute(new Float32Array(3), 3)
    geometry.setAttribute('position', pos)
    const mat = new ShaderMaterial({
      uniforms: {
        uScale: sharedUniforms.uScale,
        uWorldSize: { value: size },
        uMinPx: { value: 10 },
        uMode: { value: MODE_CODE[mode] },
        uPhase: { value: 0.9 },
        // Raw display values, like the particle and star shaders (no linear conversion), so rings match the legend.
        // (ClusterGlows still feeds linear-converted colours: its deeper, more saturated haze is the tuned look.)
        uColor: { value: new Color().setStyle(color, LinearSRGBColorSpace) },
      },
      vertexShader: MARKER_VERT,
      fragmentShader: MARKER_FRAG,
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
    })
    const pts = new Points(geometry, mat)
    pts.frustumCulled = false
    return { points: pts, position: pos, material: mat }
  }, [mode, color, size])

  useFrame(() => {
    if (fixed) {
      position.array[0] = fixed.x
      position.array[1] = fixed.y
      position.array[2] = fixed.z
      position.needsUpdate = true
      return
    }
    const id = mode === 'spike' ? runtime.spiking : (clusterId ?? -1)
    const cluster = runtime.clusters.find((c) => c.c === id)
    points.visible = id >= 0 && !!cluster
    if (!points.visible || !cluster) return
    position.array[0] = runtime.curPos[id * 3]
    position.array[1] = runtime.curPos[id * 3 + 1]
    position.array[2] = runtime.curPos[id * 3 + 2]
    position.needsUpdate = true
    material.uniforms.uWorldSize.value = glowRadius(cluster.size) * (mode === 'spike' ? 3.2 : 2.6)
    if (mode === 'spike') {
      // Reduced motion: hold the ring still instead of pulsing.
      material.uniforms.uPhase.value = runtime.reducedMotion
        ? 0.9
        : (sharedUniforms.uTime.value % 1.8) / 1.8
    }
  })

  useEffect(
    () => () => {
      points.geometry.dispose()
      material.dispose()
    },
    [points, material],
  )

  return <primitive object={points} />
}
