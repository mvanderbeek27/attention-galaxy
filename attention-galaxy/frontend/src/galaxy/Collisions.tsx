import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import {
  AdditiveBlending,
  DoubleSide,
  DynamicDrawUsage,
  Float32BufferAttribute,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  Mesh,
  ShaderMaterial,
  type Texture,
} from 'three'
import { K_MAX } from '../net/types'
import { loadDataTexture } from './bakedTexture'
import { glowRadius, runtime } from './runtime'
import { rawRgb, topicColor } from './topicStyle'
import { sharedUniforms } from './uniforms'

const ATLAS_URL = `${import.meta.env.BASE_URL}collision-atlas.png`
const ATLAS_COLS = 8
const ATLAS_ROWS = 4
const FRAME_COUNT = ATLAS_COLS * ATLAS_ROWS
const POOL_SIZE = 4
const DURATION_S = 5
const REDUCED_DURATION_S = 3
const FADE_IN_S = 0.5
const FADE_OUT_S = 1.2
const REDUCED_FADE_S = 0.8
const SIZE_PER_GLOW_RADIUS = 4
const FALLBACK_SIZE = 10
const BRIGHTNESS = 0.65
const KNOT_BRIGHTNESS = 0.35
const KNOT_WHITENESS = 0.7

const VERT = `
attribute vec3 aCenter;
attribute vec4 aParams;
attribute vec3 aTintA;
attribute vec3 aTintB;
varying vec2 vCorner;
varying vec4 vParams;
varying vec3 vTintA;
varying vec3 vTintB;
void main() {
  vec4 center = viewMatrix * vec4(aCenter, 1.0);
  vCorner = position.xy;
  vParams = aParams;
  vTintA = aTintA;
  vTintB = aTintB;
  center.xy += position.xy * aParams.x * 0.5;
  gl_Position = projectionMatrix * center;
}
`

const FRAG = `
uniform sampler2D uMap;
varying vec2 vCorner;
varying vec4 vParams;
varying vec3 vTintA;
varying vec3 vTintB;
const vec2 CELL_SIZE = vec2(${(1 / ATLAS_COLS).toFixed(6)}, ${(1 / ATLAS_ROWS).toFixed(6)});
const float LAST_FRAME = ${FRAME_COUNT - 1}.0;
vec3 cellColour(float frame, vec2 local) {
  float col = mod(frame, ${ATLAS_COLS}.0);
  float row = floor(frame / ${ATLAS_COLS}.0);
  vec2 origin = vec2(col, ${ATLAS_ROWS - 1}.0 - row) * CELL_SIZE;
  return texture2D(uMap, origin + local * CELL_SIZE).rgb;
}
void main() {
  float radius = length(vCorner);
  if (radius > 1.0) discard;
  float c = cos(vParams.y);
  float s = sin(vParams.y);
  vec2 local = mat2(c, s, -s, c) * vCorner * 0.5 + 0.5;
  float position = clamp(vParams.z, 0.0, 1.0) * LAST_FRAME;
  float lower = floor(position);
  float upper = min(lower + 1.0, LAST_FRAME);
  vec3 data = mix(cellColour(lower, local), cellColour(upper, local), position - lower);
  vec3 knotTint = mix(0.5 * (vTintA + vTintB), vec3(1.0), ${KNOT_WHITENESS.toFixed(2)});
  vec3 light = (data.r * vTintA + data.g * vTintB) * ${BRIGHTNESS.toFixed(2)} + data.b * knotTint * ${KNOT_BRIGHTNESS.toFixed(2)};
  float edge = 1.0 - smoothstep(0.82, 1.0, radius);
  gl_FragColor = vec4(light * vParams.w * edge, 1.0);
}
`

const smooth = (edge0: number, edge1: number, x: number): number => {
  const t = Math.min(Math.max((x - edge0) / (edge1 - edge0), 0), 1)
  return t * t * (3 - 2 * t)
}

function buildGeometry(): InstancedBufferGeometry {
  const geometry = new InstancedBufferGeometry()
  geometry.setAttribute('position', new Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3))
  geometry.setIndex([0, 1, 2, 0, 2, 3])
  const dynamic = (data: Float32Array, size: number, name: string) => {
    const attribute = new InstancedBufferAttribute(data, size)
    attribute.setUsage(DynamicDrawUsage)
    geometry.setAttribute(name, attribute)
  }
  dynamic(new Float32Array(POOL_SIZE * 3), 3, 'aCenter')
  dynamic(new Float32Array(POOL_SIZE * 4), 4, 'aParams')
  dynamic(new Float32Array(POOL_SIZE * 3), 3, 'aTintA')
  dynamic(new Float32Array(POOL_SIZE * 3), 3, 'aTintB')
  geometry.instanceCount = 0
  return geometry
}

function createPool() {
  return {
    active: new Uint8Array(POOL_SIZE),
    startedAt: new Float32Array(POOL_SIZE),
    survivor: new Int16Array(POOL_SIZE),
    roll: new Float32Array(POOL_SIZE),
    size: new Float32Array(POOL_SIZE),
    tintA: new Float32Array(POOL_SIZE * 3),
    tintB: new Float32Array(POOL_SIZE * 3),
    seenInto: new Int16Array(K_MAX).fill(-1),
    clock: 0,
    ready: false,
  }
}

function survivorSize(slot: number): number {
  for (const cluster of runtime.clusters) {
    if (cluster.c === slot) return glowRadius(cluster.size) * SIZE_PER_GLOW_RADIUS
  }
  return FALLBACK_SIZE
}

function spawn(pool: ReturnType<typeof createPool>, absorbed: number, survivor: number): void {
  let target = 0
  for (let i = 0; i < POOL_SIZE; i++) {
    if (!pool.active[i]) {
      target = i
      break
    }
    if (pool.startedAt[i] < pool.startedAt[target]) target = i
  }
  pool.active[target] = 1
  pool.startedAt[target] = pool.clock
  pool.survivor[target] = survivor
  pool.roll[target] = Math.random() * Math.PI * 2
  pool.size[target] = survivorSize(survivor)
  pool.tintA.set(rawRgb(topicColor(absorbed)), target * 3)
  pool.tintB.set(rawRgb(topicColor(survivor)), target * 3)
}

export function Collisions() {
  const { mesh, pool } = useMemo(() => {
    const material = new ShaderMaterial({
      uniforms: { uMap: { value: null as Texture | null } },
      vertexShader: VERT,
      fragmentShader: FRAG,
      transparent: true,
      depthWrite: false,
      side: DoubleSide,
      blending: AdditiveBlending,
    })
    const m = new Mesh(buildGeometry(), material)
    m.frustumCulled = false
    m.visible = false
    return { mesh: m, pool: createPool() }
  }, [])

  useEffect(() => {
    const stop = loadDataTexture('Collisions', ATLAS_URL, (texture) => {
      ;(mesh.material as ShaderMaterial).uniforms.uMap.value = texture
      pool.ready = true
    })
    return () => {
      pool.ready = false
      pool.active.fill(0)
      stop()
    }
  }, [mesh, pool])

  useEffect(
    () => () => {
      mesh.geometry.dispose()
      ;(mesh.material as ShaderMaterial).dispose()
    },
    [mesh],
  )

  useFrame((_, delta) => {
    pool.clock += Math.min(delta, 0.1)
    const merges = runtime.mergeInto
    for (let s = 0; s < K_MAX; s++) {
      const into = merges[s]
      if (into === pool.seenInto[s]) continue
      pool.seenInto[s] = into
      if (into >= 0 && pool.ready) spawn(pool, s, into)
    }

    const reduced = runtime.reducedMotion || sharedUniforms.uReduced.value > 0.5
    const duration = reduced ? REDUCED_DURATION_S : DURATION_S
    const geometry = mesh.geometry as InstancedBufferGeometry
    const center = geometry.getAttribute('aCenter') as InstancedBufferAttribute
    const params = geometry.getAttribute('aParams') as InstancedBufferAttribute
    const tintA = geometry.getAttribute('aTintA') as InstancedBufferAttribute
    const tintB = geometry.getAttribute('aTintB') as InstancedBufferAttribute
    let count = 0
    for (let i = 0; i < POOL_SIZE; i++) {
      if (!pool.active[i]) continue
      const age = pool.clock - pool.startedAt[i]
      if (age >= duration) {
        pool.active[i] = 0
        continue
      }
      const survivor = pool.survivor[i] * 3
      const fadeOut = reduced ? REDUCED_FADE_S : FADE_OUT_S
      const fadeIn = reduced ? REDUCED_FADE_S : FADE_IN_S
      const alpha = smooth(0, fadeIn, age) * (1 - smooth(duration - fadeOut, duration, age))
      center.setXYZ(count, runtime.curPos[survivor], runtime.curPos[survivor + 1], runtime.curPos[survivor + 2])
      params.setXYZW(count, pool.size[i], pool.roll[i], reduced ? 1 : age / duration, alpha)
      tintA.setXYZ(count, pool.tintA[i * 3], pool.tintA[i * 3 + 1], pool.tintA[i * 3 + 2])
      tintB.setXYZ(count, pool.tintB[i * 3], pool.tintB[i * 3 + 1], pool.tintB[i * 3 + 2])
      count++
    }
    geometry.instanceCount = count
    mesh.visible = count > 0
    if (count > 0) {
      center.needsUpdate = true
      params.needsUpdate = true
      tintA.needsUpdate = true
      tintB.needsUpdate = true
    }
  })

  return <primitive object={mesh} />
}
