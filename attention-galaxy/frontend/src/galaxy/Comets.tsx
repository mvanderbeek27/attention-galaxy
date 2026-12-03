import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import {
  AdditiveBlending,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  LinearFilter,
  LinearMipmapLinearFilter,
  LinearSRGBColorSpace,
  Mesh,
  ShaderMaterial,
  TextureLoader,
  Vector3,
  Float32BufferAttribute,
} from 'three'
import { K_MAX } from '../net/types'
import { glowRadius, runtime } from './runtime'
import { SCENERY_ON } from './scenery'
import { rawRgb, topicColor } from './topicStyle'
import { sharedUniforms } from './uniforms'

const ATLAS_URL = `${import.meta.env.BASE_URL}comet-atlas.png`
const COMET_SLOTS = 3
const METEOR_SLOTS = 5
const POOL = COMET_SLOTS + METEOR_SLOTS
const COMET_RADIUS = 450
const COMET_SECONDS = 2.2
const COMET_LENGTH = 90
const METEOR_LENGTH = 46
const METEOR_INTENSITY = 0.4
const COMET_INTENSITY = 0.85
const NEVER = -1e9

const VERT = `
attribute vec2 aCorner;
attribute vec4 aStart;
attribute vec4 aEnd;
attribute vec4 aCtrl;
attribute vec4 aTint;
uniform float uTime;
varying vec2 vUv;
varying vec4 vTint;
varying float vFade;

vec3 bezier(vec3 a, vec3 c, vec3 b, float s) {
  float k = 1.0 - s;
  return k * k * a + 2.0 * k * s * c + s * s * b;
}

void main() {
  float duration = aEnd.w;
  float p = (uTime - aStart.w) / duration;
  float isComet = step(aCtrl.w, 0.5);
  if (p < 0.0 || p > 1.0) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    return;
  }
  float eased = mix(p, 1.0 - pow(1.0 - p, 3.0), isComet);
  vec3 head = bezier(aStart.xyz, aCtrl.xyz, aEnd.xyz, eased);
  vec3 ahead = bezier(aStart.xyz, aCtrl.xyz, aEnd.xyz, min(eased + 0.02, 1.0));
  vec3 behind = bezier(aStart.xyz, aCtrl.xyz, aEnd.xyz, max(eased - 0.02, 0.0));
  vec4 viewHead = viewMatrix * vec4(head, 1.0);
  vec2 travel = (viewMatrix * vec4(ahead - behind, 0.0)).xy;
  vec2 dir = length(travel) > 1e-4 ? normalize(travel) : vec2(1.0, 0.0);
  vec2 side = vec2(-dir.y, dir.x);
  float length_ = mix(${METEOR_LENGTH.toFixed(1)}, ${COMET_LENGTH.toFixed(1)}, isComet);
  float height = length_ * 0.25;
  float shrink = mix(1.0, 0.55 + 0.45 * (1.0 - p), isComet);
  vec2 local = aCorner * vec2(length_, height) * shrink;
  vec2 center = viewHead.xy - dir * 0.38 * length_ * shrink;
  vec4 view = vec4(center + dir * local.x + side * local.y, viewHead.z, 1.0);
  gl_Position = projectionMatrix * view;
  vUv = vec2(aCorner.x + 0.5, aCorner.y + 0.5);
  vTint = aTint;
  float fadeIn = smoothstep(0.0, mix(0.2, 0.08, isComet), p);
  float fadeOut = mix(1.0 - smoothstep(0.35, 1.0, p), 1.0 - smoothstep(0.7, 1.0, p), isComet);
  vFade = fadeIn * fadeOut;
}
`

const FRAG = `
uniform sampler2D uMap;
varying vec2 vUv;
varying vec4 vTint;
varying float vFade;

void main() {
  float cell = step(vTint.w, 0.0);
  vec2 uv = vec2((vUv.x + cell) * 0.5, vUv.y);
  vec2 texel = texture2D(uMap, uv).rg;
  float body = texel.r;
  float core = texel.g;
  vec3 color = mix(vTint.rgb, vec3(1.0), core) * body;
  gl_FragColor = vec4(color * vFade * abs(vTint.w), 1.0);
}
`

interface Pool {
  mesh: Mesh
  material: ShaderMaterial
  start: InstancedBufferAttribute
  end: InstancedBufferAttribute
  ctrl: InstancedBufferAttribute
  tint: InstancedBufferAttribute
  endTime: Float32Array
}

function buildPool(): Pool {
  const geometry = new InstancedBufferGeometry()
  geometry.setAttribute(
    'position',
    new Float32BufferAttribute([-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0], 3),
  )
  geometry.setAttribute('aCorner', new Float32BufferAttribute([-0.5, -0.5, 0.5, -0.5, 0.5, 0.5, -0.5, 0.5], 2))
  geometry.setIndex([0, 1, 2, 0, 2, 3])
  geometry.instanceCount = POOL
  const make = (init: number[]) => {
    const a = new InstancedBufferAttribute(new Float32Array(POOL * 4), 4)
    for (let i = 0; i < POOL; i++) a.set(init, i * 4)
    return a
  }
  const start = make([0, 0, 0, NEVER])
  const end = make([0, 0, 0, 1])
  const ctrl = make([0, 0, 0, 0])
  const tint = make([1, 1, 1, 1])
  geometry.setAttribute('aStart', start)
  geometry.setAttribute('aEnd', end)
  geometry.setAttribute('aCtrl', ctrl)
  geometry.setAttribute('aTint', tint)
  const material = new ShaderMaterial({
    uniforms: { uTime: sharedUniforms.uTime, uMap: { value: null } },
    vertexShader: VERT,
    fragmentShader: FRAG,
    transparent: true,
    depthWrite: false,
    depthTest: false,
    blending: AdditiveBlending,
  })
  const mesh = new Mesh(geometry, material)
  mesh.frustumCulled = false
  mesh.renderOrder = 5
  mesh.visible = false
  return { mesh, material, start, end, ctrl, tint, endTime: new Float32Array(POOL).fill(NEVER) }
}

const camPos = new Vector3()
const camRight = new Vector3()
const camUp = new Vector3()
const camBack = new Vector3()
const from = new Vector3()
const to = new Vector3()
const mid = new Vector3()
const side = new Vector3()
const along = new Vector3()

function freeSlot(pool: Pool, first: number, count: number, now: number): number {
  for (let i = first; i < first + count; i++) if (pool.endTime[i] < now) return i
  return -1
}

function write(
  pool: Pool,
  i: number,
  now: number,
  seconds: number,
  a: Vector3,
  c: Vector3,
  b: Vector3,
  rgb: [number, number, number],
  intensity: number,
  isComet: boolean,
): void {
  pool.start.set([a.x, a.y, a.z, now], i * 4)
  pool.end.set([b.x, b.y, b.z, seconds], i * 4)
  pool.ctrl.set([c.x, c.y, c.z, isComet ? 0 : 1], i * 4)
  pool.tint.set([rgb[0], rgb[1], rgb[2], isComet ? intensity : -intensity], i * 4)
  pool.start.needsUpdate = true
  pool.end.needsUpdate = true
  pool.ctrl.needsUpdate = true
  pool.tint.needsUpdate = true
  pool.endTime[i] = now + seconds
}

function launchComet(pool: Pool, slot: number, now: number): void {
  const i = freeSlot(pool, 0, COMET_SLOTS, now)
  if (i < 0) return
  const k = slot * 3
  to.set(runtime.curPos[k], runtime.curPos[k + 1], runtime.curPos[k + 2])
  const angle = (55 + Math.random() * 25) * (Math.PI / 180)
  const phi = Math.random() * Math.PI * 2
  from
    .copy(camBack)
    .multiplyScalar(Math.cos(angle))
    .addScaledVector(camRight, Math.sin(angle) * Math.cos(phi))
    .addScaledVector(camUp, Math.sin(angle) * Math.sin(phi) * 0.6)
    .normalize()
    .multiplyScalar(COMET_RADIUS)
  along.subVectors(to, from)
  side.crossVectors(along, camUp).normalize()
  mid.addVectors(from, to).multiplyScalar(0.5).addScaledVector(side, along.length() * 0.18 * (Math.random() < 0.5 ? 1 : -1))
  write(pool, i, sharedUniforms.uTime.value, COMET_SECONDS, from, mid, to, rawRgb(topicColor(slot)), COMET_INTENSITY, true)
}

function launchMeteor(pool: Pool, slot: number, now: number): void {
  const i = freeSlot(pool, COMET_SLOTS, METEOR_SLOTS, now)
  if (i < 0) return
  const k = slot * 3
  const radius = glowRadius(runtime.clusters.find((c) => c.c === slot)?.size ?? 0)
  const theta = Math.random() * Math.PI * 2
  along.set(0, 0, 0).addScaledVector(camRight, Math.cos(theta)).addScaledVector(camUp, Math.sin(theta)).normalize()
  side.crossVectors(along, camBack).normalize()
  const offset = radius * (0.7 + Math.random() * 0.9)
  const reach = 30 + Math.random() * 20
  from
    .set(runtime.curPos[k], runtime.curPos[k + 1], runtime.curPos[k + 2])
    .addScaledVector(side, offset * (Math.random() < 0.5 ? 1 : -1))
    .addScaledVector(along, -reach * 0.5)
  to.copy(from).addScaledVector(along, reach)
  mid.addVectors(from, to).multiplyScalar(0.5)
  const [r, g, b] = rawRgb(topicColor(slot))
  const rgb: [number, number, number] = [0.75 + 0.25 * r, 0.75 + 0.25 * g, 0.75 + 0.25 * b]
  write(pool, i, sharedUniforms.uTime.value, 0.5 + Math.random() * 0.3, from, mid, to, rgb, METEOR_INTENSITY, false)
}

export function Comets() {
  const pool = useMemo(buildPool, [])
  const seenBirth = useMemo(() => new Float32Array(K_MAX).fill(NEVER), [])
  const state = useMemo(() => ({ nextMeteor: 0, primed: false }), [])

  useEffect(() => {
    let live = true
    const tex = new TextureLoader().load(
      ATLAS_URL,
      () => {
        if (!live) return
        pool.material.uniforms.uMap.value = tex
        pool.mesh.visible = true
      },
      undefined,
      () => console.warn(`Comets: could not load ${ATLAS_URL}; no comets or meteors`),
    )
    tex.colorSpace = LinearSRGBColorSpace
    tex.minFilter = LinearMipmapLinearFilter
    tex.magFilter = LinearFilter
    return () => {
      live = false
      tex.dispose()
    }
  }, [pool])

  useEffect(
    () => () => {
      pool.mesh.geometry.dispose()
      pool.material.dispose()
    },
    [pool],
  )

  useFrame(({ camera }) => {
    if (!SCENERY_ON || !pool.mesh.visible) return
    if (!state.primed) {
      seenBirth.set(runtime.slotBirth)
      state.primed = true
    }
    if (runtime.reducedMotion) {
      seenBirth.set(runtime.slotBirth)
      return
    }
    const now = sharedUniforms.uTime.value
    let basis = false
    const ensureBasis = () => {
      if (basis) return
      basis = true
      camera.matrixWorld.extractBasis(camRight, camUp, camBack)
      camPos.setFromMatrixPosition(camera.matrixWorld)
      camBack.copy(camPos).normalize()
    }
    for (let s = 0; s < K_MAX; s++) {
      const born = runtime.slotBirth[s]
      if (born === seenBirth[s]) continue
      seenBirth[s] = born
      if (!runtime.slotLive[s] || now - born > 1) continue
      ensureBasis()
      launchComet(pool, s, now)
    }
    const spiking = runtime.spiking
    if (spiking < 0 || !runtime.slotLive[spiking]) {
      state.nextMeteor = 0
      return
    }
    if (state.nextMeteor === 0) state.nextMeteor = now + 0.8 + Math.random() * 1.2
    if (now >= state.nextMeteor) {
      state.nextMeteor = now + 2 + Math.random() * 2
      ensureBasis()
      launchMeteor(pool, spiking, now)
    }
  })

  return <primitive object={pool.mesh} />
}
