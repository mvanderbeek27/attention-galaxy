import { useEffect, useMemo } from 'react'
import {
  AddEquation,
  Color,
  CustomBlending,
  DoubleSide,
  Float32BufferAttribute,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  LinearSRGBColorSpace,
  Mesh,
  OneFactor,
  OneMinusSrcAlphaFactor,
  ShaderMaterial,
  Vector3,
} from 'three'
import { SECONDS_PER_TURN, TWO_PI, loadDataTexture } from './bakedTexture'
import { sharedUniforms } from './uniforms'

const CLOUDS_URL = `${import.meta.env.BASE_URL}gas-clouds.webp`
const ATLAS_COLS = 3
const ATLAS_ROWS = 2
const EMISSION_GAIN = 0.4
const DUST_STRENGTH = 0.55

const ROSE = ['#b8687e', '#c98a76'] as const
const TEAL = ['#4d98a0', '#6fa6a2'] as const
const VIOLET = ['#8672b8', '#a98ab0'] as const
const SMOKE = ['#6d6584', '#85708a'] as const

interface CloudSpec {
  direction: [number, number, number]
  distance: number
  size: number
  cell: number
  tints: readonly [string, string]
  gain: number
  dust: number
  turns: number
}

const CLOUDS: CloudSpec[] = [
  { direction: [-0.6, 0.35, -0.7], distance: 700, size: 360, cell: 0, tints: ROSE, gain: 1, dust: 0.6, turns: 1 },
  { direction: [0.62, -0.3, -0.72], distance: 720, size: 340, cell: 2, tints: VIOLET, gain: 1, dust: 0.5, turns: -1 },
  { direction: [0.8, 0.45, -0.4], distance: 560, size: 300, cell: 1, tints: TEAL, gain: 1, dust: 0.5, turns: 1 },
  { direction: [-0.3, 0.8, -0.5], distance: 620, size: 320, cell: 4, tints: TEAL, gain: 0.9, dust: 0.5, turns: -1 },
  { direction: [-0.85, -0.3, -0.45], distance: 760, size: 380, cell: 3, tints: SMOKE, gain: 0.9, dust: 0.9, turns: 1 },
  { direction: [0.15, -0.65, -0.75], distance: 820, size: 400, cell: 5, tints: ROSE, gain: 0.9, dust: 0.6, turns: -1 },
  { direction: [0.92, -0.2, 0.15], distance: 500, size: 300, cell: 3, tints: SMOKE, gain: 0.8, dust: 0.9, turns: -1 },
  { direction: [-0.9, 0.15, 0.3], distance: 540, size: 320, cell: 2, tints: VIOLET, gain: 1, dust: 0.5, turns: 1 },
]

const VERT = `
attribute vec3 aCenter;
attribute vec4 aShape;
attribute vec4 aParams;
attribute vec3 aCool;
attribute vec3 aWarm;
uniform float uTime;
uniform float uReduced;
varying vec2 vCorner;
varying float vAngle;
varying float vCell;
varying vec3 vCool;
varying vec3 vWarm;
varying vec2 vWeights;
void main() {
  vec4 center = viewMatrix * vec4(aCenter, 1.0);
  float size = aShape.x;
  float fade = smoothstep(0.3 * size, 0.85 * size, length(center.xyz));
  float clock = uReduced > 0.5 ? 0.0 : uTime;
  vAngle = aShape.z + clock * aShape.w;
  vCell = aShape.y;
  vCorner = position.xy;
  vCool = aCool;
  vWarm = aWarm;
  vWeights = vec2(aParams.x * fade, aParams.y * fade);
  center.xy += position.xy * size * 0.5;
  gl_Position = projectionMatrix * center;
}
`

const FRAG = `
uniform sampler2D uMap;
varying vec2 vCorner;
varying float vAngle;
varying float vCell;
varying vec3 vCool;
varying vec3 vWarm;
varying vec2 vWeights;
const vec2 CELL_SIZE = vec2(${(1 / ATLAS_COLS).toFixed(6)}, ${(1 / ATLAS_ROWS).toFixed(6)});
void main() {
  if (dot(vCorner, vCorner) > 1.0) discard;
  float c = cos(vAngle);
  float s = sin(vAngle);
  vec2 local = mat2(c, s, -s, c) * vCorner * 0.5 + 0.5;
  float col = mod(vCell, ${ATLAS_COLS}.0);
  float row = floor(vCell / ${ATLAS_COLS}.0);
  vec2 origin = vec2(col, ${ATLAS_ROWS - 1}.0 - row) * CELL_SIZE;
  vec3 data = texture2D(uMap, origin + local * CELL_SIZE).rgb;
  float warmth = clamp(data.b / max(data.r, 0.02), 0.0, 1.0);
  vec3 light = mix(vCool, vWarm, warmth) * data.r * vWeights.x;
  gl_FragColor = vec4(light, clamp(data.g * vWeights.y, 0.0, 1.0));
}
`

function buildGeometry(): InstancedBufferGeometry {
  const geometry = new InstancedBufferGeometry()
  geometry.setAttribute('position', new Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3))
  geometry.setIndex([0, 1, 2, 0, 2, 3])
  const count = CLOUDS.length
  const center = new Float32Array(count * 3)
  const shape = new Float32Array(count * 4)
  const params = new Float32Array(count * 4)
  const cool = new Float32Array(count * 3)
  const warm = new Float32Array(count * 3)
  const direction = new Vector3()
  const tint = new Color()
  CLOUDS.forEach((cloud, i) => {
    direction.set(...cloud.direction).normalize().multiplyScalar(cloud.distance)
    center.set([direction.x, direction.y, direction.z], i * 3)
    const phase = (i * 2.399963) % TWO_PI
    shape.set([cloud.size, cloud.cell, phase, (cloud.turns * TWO_PI) / SECONDS_PER_TURN], i * 4)
    params.set([cloud.gain * EMISSION_GAIN, cloud.dust * DUST_STRENGTH, 0, 0], i * 4)
    cool.set(tint.setStyle(cloud.tints[0], LinearSRGBColorSpace).toArray(), i * 3)
    warm.set(tint.setStyle(cloud.tints[1], LinearSRGBColorSpace).toArray(), i * 3)
  })
  geometry.setAttribute('aCenter', new InstancedBufferAttribute(center, 3))
  geometry.setAttribute('aShape', new InstancedBufferAttribute(shape, 4))
  geometry.setAttribute('aParams', new InstancedBufferAttribute(params, 4))
  geometry.setAttribute('aCool', new InstancedBufferAttribute(cool, 3))
  geometry.setAttribute('aWarm', new InstancedBufferAttribute(warm, 3))
  geometry.instanceCount = count
  return geometry
}

export function GasClouds() {
  const mesh = useMemo(() => {
    const material = new ShaderMaterial({
      uniforms: {
        uMap: { value: null },
        uTime: sharedUniforms.uTime,
        uReduced: sharedUniforms.uReduced,
      },
      vertexShader: VERT,
      fragmentShader: FRAG,
      transparent: true,
      depthWrite: false,
      depthTest: false,
      side: DoubleSide,
      blending: CustomBlending,
      blendEquation: AddEquation,
      blendSrc: OneFactor,
      blendDst: OneMinusSrcAlphaFactor,
      blendSrcAlpha: OneFactor,
      blendDstAlpha: OneMinusSrcAlphaFactor,
    })
    const m = new Mesh(buildGeometry(), material)
    m.renderOrder = -0.5
    m.frustumCulled = false
    m.visible = false
    return m
  }, [])

  useEffect(
    () =>
      loadDataTexture('GasClouds', CLOUDS_URL, (texture) => {
        ;(mesh.material as ShaderMaterial).uniforms.uMap.value = texture
        mesh.visible = true
      }),
    [mesh],
  )

  useEffect(
    () => () => {
      mesh.geometry.dispose()
      ;(mesh.material as ShaderMaterial).dispose()
    },
    [mesh],
  )

  return <primitive object={mesh} />
}
