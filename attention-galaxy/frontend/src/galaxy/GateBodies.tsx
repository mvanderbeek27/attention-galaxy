import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import { AdditiveBlending, BufferAttribute, BufferGeometry, Points, ShaderMaterial, Vector2 } from 'three'
import { useFeed } from '../net/hooks'
import type { StatusMessage } from '../net/types'
import { GATE_FRAG, GATE_VERT } from './shaders'
import { GATE_SPRITES } from './sprites'
import { GATE_BLUESKY, GATE_WIKIPEDIA } from './runtime'
import { sharedUniforms } from './uniforms'

const BODY_WORLD_SIZE = 17
const IDLE_DRIVE = 0.1
const BLUESKY_FULL_DRIVE_RATE = 20
const WIKIPEDIA_FULL_DRIVE_RATE = 4
const STALE_AFTER_MS = 6000
const DRIVE_EASE_S = 1.5

function driveFor(rate: number, connected: boolean, fullAt: number): number {
  if (!connected || !(rate > 0)) return IDLE_DRIVE
  return IDLE_DRIVE + (1 - IDLE_DRIVE) * (1 - Math.exp(-rate / fullAt))
}

export function GateBodies() {
  const feed = useFeed()
  const { points, material, goal, drive } = useMemo(() => {
    const geometry = new BufferGeometry()
    const position = new BufferAttribute(
      new Float32Array([GATE_BLUESKY.x, GATE_BLUESKY.y, GATE_BLUESKY.z, GATE_WIKIPEDIA.x, GATE_WIKIPEDIA.y, GATE_WIKIPEDIA.z]),
      3,
    )
    geometry.setAttribute('position', position)
    geometry.setAttribute('aKind', new BufferAttribute(new Float32Array([0, 1]), 1))
    const driveUniform = new Vector2(IDLE_DRIVE, IDLE_DRIVE)
    const mat = new ShaderMaterial({
      uniforms: {
        uScale: sharedUniforms.uScale,
        uTime: sharedUniforms.uTime,
        uReduced: sharedUniforms.uReduced,
        uWorldSize: { value: BODY_WORLD_SIZE },
        uSheet: { value: GATE_SPRITES },
        uDrive: { value: driveUniform },
      },
      vertexShader: GATE_VERT,
      fragmentShader: GATE_FRAG,
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
    })
    const pts = new Points(geometry, mat)
    pts.frustumCulled = false
    return { points: pts, material: mat, goal: new Vector2(IDLE_DRIVE, IDLE_DRIVE), drive: driveUniform }
  }, [])

  useEffect(() => {
    let receivedAt = 0
    const apply = (status: StatusMessage | null) => {
      if (!status) return
      receivedAt = performance.now()
      goal.set(
        driveFor(status.sources?.bluesky?.rate ?? 0, status.sources?.bluesky?.connected ?? false, BLUESKY_FULL_DRIVE_RATE),
        driveFor(status.sources?.wikipedia?.rate ?? 0, status.sources?.wikipedia?.connected ?? false, WIKIPEDIA_FULL_DRIVE_RATE),
      )
    }
    apply(feed.lastStatus)
    const off = feed.status.on(apply)
    const watchdog = window.setInterval(() => {
      if (performance.now() - receivedAt > STALE_AFTER_MS) goal.set(IDLE_DRIVE, IDLE_DRIVE)
    }, 1000)
    return () => {
      off()
      window.clearInterval(watchdog)
    }
  }, [feed, goal])

  useFrame((_, delta) => {
    const ease = 1 - Math.exp(-Math.min(delta, 0.1) / DRIVE_EASE_S)
    drive.x += (goal.x - drive.x) * ease
    drive.y += (goal.y - drive.y) * ease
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
