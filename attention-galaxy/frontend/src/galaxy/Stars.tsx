import { useEffect, useMemo } from 'react'
import { BufferAttribute, BufferGeometry, Points, ShaderMaterial } from 'three'
import { STAR_FRAG, STAR_VERT } from './shaders'
import { sharedUniforms } from './uniforms'

const COUNT = 1800

/** A faint backdrop of stars on a distant shell: mostly tiny, a few brighter, a few warm. */
export function Stars() {
  const points = useMemo(() => {
    const pos = new Float32Array(COUNT * 3)
    const star = new Float32Array(COUNT * 3)
    for (let i = 0; i < COUNT; i++) {
      const u = Math.random() * 2 - 1
      const th = Math.random() * Math.PI * 2
      const r = 900 + Math.random() * 200
      const s = Math.sqrt(1 - u * u)
      pos[i * 3] = r * s * Math.cos(th)
      pos[i * 3 + 1] = r * u
      pos[i * 3 + 2] = r * s * Math.sin(th)
      // Size skewed small: cubing a uniform puts ~80% of stars under 1.7 px.
      star[i * 3] = 1.0 + 1.8 * Math.random() ** 3
      star[i * 3 + 1] = Math.random() * 10
      star[i * 3 + 2] = Math.random() < 0.18 ? 0.5 + Math.random() * 0.5 : Math.random() * 0.25
    }
    const geometry = new BufferGeometry()
    geometry.setAttribute('position', new BufferAttribute(pos, 3))
    geometry.setAttribute('aStar', new BufferAttribute(star, 3))
    const material = new ShaderMaterial({
      uniforms: { uTime: sharedUniforms.uTime, uReduced: sharedUniforms.uReduced },
      vertexShader: STAR_VERT,
      fragmentShader: STAR_FRAG,
      transparent: true,
      depthWrite: false,
    })
    const p = new Points(geometry, material)
    p.frustumCulled = false
    p.renderOrder = -0.45
    return p
  }, [])

  useEffect(
    () => () => {
      points.geometry.dispose()
      ;(points.material as ShaderMaterial).dispose()
    },
    [points],
  )

  return <primitive object={points} />
}
