import { useEffect, useMemo } from 'react'
import { BufferAttribute, BufferGeometry, Points, PointsMaterial } from 'three'

const COUNT = 1200

/** A static, faint backdrop of stars on a distant shell. */
export function Stars() {
  const points = useMemo(() => {
    const arr = new Float32Array(COUNT * 3)
    for (let i = 0; i < COUNT; i++) {
      const u = Math.random() * 2 - 1
      const th = Math.random() * Math.PI * 2
      const r = 900 + Math.random() * 200
      const s = Math.sqrt(1 - u * u)
      arr[i * 3] = r * s * Math.cos(th)
      arr[i * 3 + 1] = r * u
      arr[i * 3 + 2] = r * s * Math.sin(th)
    }
    const geometry = new BufferGeometry()
    geometry.setAttribute('position', new BufferAttribute(arr, 3))
    const material = new PointsMaterial({
      color: '#8a93b8',
      size: 1.3,
      sizeAttenuation: false,
      transparent: true,
      opacity: 0.45,
      depthWrite: false,
    })
    const p = new Points(geometry, material)
    p.frustumCulled = false
    return p
  }, [])

  useEffect(
    () => () => {
      points.geometry.dispose()
      ;(points.material as PointsMaterial).dispose()
    },
    [points],
  )

  return <primitive object={points} />
}
