import { useEffect, useRef } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import { PerspectiveCamera, Vector3 } from 'three'
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib'
import { K_MAX } from '../net/types'
import {
  GATE_BLUESKY,
  GATE_WIKIPEDIA,
  SLOT_GATE_B,
  SLOT_GATE_W,
  glowRadius,
  nowSec,
  runtime,
  stepSlots,
} from './runtime'
import { sharedUniforms } from './uniforms'

const EASE_RATE = 2.2 // 1/s: cluster positions close ~90% of the gap in about a second
const FLY_SECONDS = 0.9
const FLY_DISTANCE = 90
const CLICK_MAX_MOVE_PX = 5
const CLICK_MAX_MS = 400
/** On load the camera glides in from further out to its home position. */
const INTRO_SECONDS = 2.8
const INTRO_FROM = new Vector3(0, 150, 640)
/** After this long without input the view starts a slow orbit (about 4 min per turn at 30 fps). */
const IDLE_SECONDS = 25
const IDLE_SPEED = 0.5

/** Smootherstep: zero velocity and acceleration at both ends, so moves start and land softly. */
function smoother(t: number): number {
  return t * t * t * (t * (t * 6 - 15) + 10)
}

interface Fly {
  start: number
  duration: number
  fromPos: Vector3
  fromTarget: Vector3
  toPos: Vector3
  toTarget: Vector3
}

const tmp = new Vector3()

/**
 * Per-frame glue inside the Canvas: advances the shader clock, eases cluster
 * positions toward the latest snapshot, projects clusters/gates to the screen
 * for the DOM labels, runs the camera fly-to, and turns clicks into picks.
 */
export function SceneRig({
  onSelect,
}: {
  onSelect: (id: number) => void
}) {
  const { camera, size, gl } = useThree()
  const controls = useRef<OrbitControlsImpl>(null)
  const fly = useRef<Fly | null>(null)
  const lastInput = useRef(0)
  const onSelectRef = useRef(onSelect)
  onSelectRef.current = onSelect

  // Intro glide, as an ordinary fly so any user input cancels it. Skipped for reduced motion.
  // Reads the media query directly: runtime.reducedMotion is set by the parent's effect,
  // which runs after this child effect on first mount. The orbit target starts at the origin.
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const home = camera.position.clone()
    camera.position.copy(INTRO_FROM)
    fly.current = {
      start: nowSec(),
      duration: INTRO_SECONDS,
      fromPos: INTRO_FROM.clone(),
      fromTarget: new Vector3(),
      toPos: home,
      toTarget: new Vector3(),
    }
    return () => {
      // StrictMode remounts: put the camera back so the second run starts from the same place.
      camera.position.copy(home)
      fly.current = null
    }
  }, [camera])

  useFrame((_state, dt) => {
    const cam = camera as PerspectiveCamera
    sharedUniforms.uTime.value = nowSec()
    sharedUniforms.uReduced.value = runtime.reducedMotion ? 1 : 0
    const dpr = gl.getPixelRatio()
    const heightPx = size.height * dpr
    sharedUniforms.uScale.value = heightPx / (2 * Math.tan((cam.fov * Math.PI) / 360))

    // Ease positions so clusters drift instead of jumping.
    const k = 1 - Math.exp(-EASE_RATE * Math.min(dt, 0.1))
    const cur = runtime.curPos
    const tgt = runtime.targetPos
    stepSlots(nowSec(), Math.min(dt, 0.1))
    for (let i = 0; i < K_MAX * 3; i++) cur[i] += (tgt[i] - cur[i]) * k
    const uPos = sharedUniforms.uClusterPos.value
    const uSlot = sharedUniforms.uSlot.value
    for (let i = 0; i < K_MAX; i++) {
      uPos[i].set(cur[i * 3], cur[i * 3 + 1], cur[i * 3 + 2])
      uSlot[i].set(runtime.slotAlpha[i], runtime.slotSince[i])
    }

    runFly(nowSec(), cam)

    // Idle drift: a slow orbit once nobody has touched the view for a while.
    const ctl = controls.current
    if (ctl) {
      const idle = !fly.current && !runtime.reducedMotion && nowSec() - lastInput.current > IDLE_SECONDS
      if (ctl.autoRotate !== idle) ctl.autoRotate = idle
    }

    // Project clusters and gates to CSS pixels for labels and picking.
    cam.updateMatrixWorld()
    for (let i = 0; i < K_MAX; i++) {
      tmp.set(cur[i * 3], cur[i * 3 + 1], cur[i * 3 + 2])
      project(tmp, cam, i)
    }
    project(tmp.copy(GATE_BLUESKY), cam, SLOT_GATE_B)
    project(tmp.copy(GATE_WIKIPEDIA), cam, SLOT_GATE_W)

    // Glow diameter in px for hit-testing, matching the glow shader.
    for (const c of runtime.clusters) {
      if (c.c < 0 || c.c >= K_MAX) continue
      const dist = Math.max(1, distanceTo(cam, c.c))
      const r = glowRadius(c.size)
      runtime.glowPx[c.c] = Math.min(240, (r * 2 * sharedUniforms.uScale.value) / dist / dpr)
    }
  })

  function project(v: Vector3, cam: PerspectiveCamera, slot: number) {
    v.project(cam)
    const visible = v.z > -1 && v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1
    runtime.screen[slot * 3] = (v.x * 0.5 + 0.5) * size.width
    runtime.screen[slot * 3 + 1] = (-v.y * 0.5 + 0.5) * size.height
    runtime.screen[slot * 3 + 2] = visible ? 1 : 0
  }

  function distanceTo(cam: PerspectiveCamera, id: number): number {
    tmp.set(runtime.curPos[id * 3], runtime.curPos[id * 3 + 1], runtime.curPos[id * 3 + 2])
    return tmp.applyMatrix4(cam.matrixWorldInverse).z * -1
  }

  function runFly(elapsed: number, cam: PerspectiveCamera) {
    const f = fly.current
    const ctl = controls.current
    if (!f || !ctl) return
    const t = Math.min(1, (elapsed - f.start) / f.duration)
    const e = smoother(t)
    cam.position.lerpVectors(f.fromPos, f.toPos, e)
    ctl.target.lerpVectors(f.fromTarget, f.toTarget, e)
    ctl.update()
    if (t >= 1) fly.current = null
  }

  // Picking: nearest cluster glow to the pointer, only for clicks (not drags).
  useEffect(() => {
    const el = gl.domElement
    let down: { x: number; y: number; t: number } | null = null

    const pickAt = (clientX: number, clientY: number): number => {
      const rect = el.getBoundingClientRect()
      const x = clientX - rect.left
      const y = clientY - rect.top
      let best = -1
      let bestD = Infinity
      for (const c of runtime.clusters) {
        const i = c.c
        if (i < 0 || i >= K_MAX || runtime.screen[i * 3 + 2] === 0 || runtime.slotAlpha[i] < 0.3) continue
        const d = Math.hypot(runtime.screen[i * 3] - x, runtime.screen[i * 3 + 1] - y)
        const reach = Math.max(runtime.glowPx[i] * 0.5, 16)
        if (d < reach && d < bestD) {
          best = i
          bestD = d
        }
      }
      return best
    }

    const onDown = (e: PointerEvent) => {
      down = { x: e.clientX, y: e.clientY, t: performance.now() }
      lastInput.current = nowSec()
    }
    const onUp = (e: PointerEvent) => {
      if (!down) return
      const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y)
      const quick = performance.now() - down.t < CLICK_MAX_MS
      down = null
      if (moved > CLICK_MAX_MOVE_PX || !quick) return
      onSelectRef.current(pickAt(e.clientX, e.clientY)) // -1 clears the selection
    }
    const onDouble = (e: MouseEvent) => {
      const id = pickAt(e.clientX, e.clientY)
      if (id < 0) return
      onSelectRef.current(id)
      const ctl = controls.current
      if (!ctl) return
      const target = new Vector3(
        runtime.curPos[id * 3],
        runtime.curPos[id * 3 + 1],
        runtime.curPos[id * 3 + 2],
      )
      const dir = camera.position.clone().sub(target).normalize()
      fly.current = {
        start: nowSec(),
        duration: FLY_SECONDS,
        fromPos: camera.position.clone(),
        fromTarget: ctl.target.clone(),
        toPos: target.clone().addScaledVector(dir, FLY_DISTANCE),
        toTarget: target,
      }
    }
    el.addEventListener('pointerdown', onDown)
    el.addEventListener('pointerup', onUp)
    el.addEventListener('dblclick', onDouble)
    return () => {
      el.removeEventListener('pointerdown', onDown)
      el.removeEventListener('pointerup', onUp)
      el.removeEventListener('dblclick', onDouble)
    }
  }, [gl, camera])

  return (
    <OrbitControls
      ref={controls}
      makeDefault
      enableDamping
      dampingFactor={0.08}
      rotateSpeed={0.6}
      minDistance={40}
      maxDistance={700}
      autoRotateSpeed={IDLE_SPEED}
      onStart={() => {
        fly.current = null // the user took over
        lastInput.current = nowSec()
      }}
      onEnd={() => {
        // Count idle time from release, so a long drag never hands over to the drift mid-gesture.
        // (OrbitControls fires start/end for wheel and touch too.)
        lastInput.current = nowSec()
      }}
    />
  )
}
