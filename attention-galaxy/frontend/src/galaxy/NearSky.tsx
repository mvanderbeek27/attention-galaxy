import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import {
  AdditiveBlending,
  BackSide,
  BufferAttribute,
  BufferGeometry,
  ClampToEdgeWrapping,
  Color,
  Group,
  LinearFilter,
  LinearSRGBColorSpace,
  Mesh,
  Points,
  RepeatWrapping,
  ShaderMaterial,
  SphereGeometry,
  type Texture,
  TextureLoader,
} from 'three'
import { runtime } from './runtime'
import { sharedUniforms } from './uniforms'

const WISPS_URL = `${import.meta.env.BASE_URL}wisps.webp`
const WISP_RADIUS = 1250
const WISP_GAIN = 0.09
const WISP_FADE_IN = 2.5
const DUST_COUNT = 400
const DUST_INNER = 180
const DUST_OUTER = 600

const WISP_VERT = /* glsl */ `
varying vec3 vDir;
void main() {
  vDir = position;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`

const WISP_FRAG = /* glsl */ `
uniform sampler2D uMap;
uniform float uGain;
uniform vec3 uTint;
uniform float uTime;
uniform float uReduced;
varying vec3 vDir;
const float PI = 3.141592653589793;
const float TURN_SECONDS = 900.0;
void main() {
  vec3 d = normalize(vDir);
  float turn = uReduced > 0.5 ? 0.0 : uTime / TURN_SECONDS;
  vec2 uv = vec2(atan(d.z, d.x) / (2.0 * PI) + 0.5 + turn, asin(clamp(d.y, -1.0, 1.0)) / PI + 0.5);
  float wisp = texture2D(uMap, uv).r;
  gl_FragColor = vec4(uTint * wisp * uGain, 1.0);
}
`

const DUST_VERT = /* glsl */ `
uniform float uTime;
uniform float uReduced;
uniform float uScale;
attribute vec4 aDust;
varying float vAlpha;
varying float vWarm;
void main() {
  float t = uReduced > 0.5 ? 0.0 : uTime;
  float ph = aDust.y;
  vec3 drift = vec3(
    sin(t * (0.10 + 0.04 * fract(ph * 1.7)) + ph * 6.2831),
    sin(t * (0.08 + 0.04 * fract(ph * 2.3)) + ph * 12.566),
    sin(t * (0.09 + 0.04 * fract(ph * 3.1)) + ph * 18.849)
  ) * 7.0;
  vec4 mv = modelViewMatrix * vec4(position + drift, 1.0);
  float dist = max(-mv.z, 1.0);
  gl_PointSize = clamp(aDust.x * uScale / dist, 1.5, 5.0);
  vAlpha = 0.34 * smoothstep(30.0, 110.0, dist);
  vWarm = aDust.z;
  gl_Position = projectionMatrix * mv;
}
`

const DUST_FRAG = /* glsl */ `
varying float vAlpha;
varying float vWarm;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  if (d > 1.0) discard;
  float a = 1.0 - smoothstep(0.0, 1.0, d);
  vec3 col = mix(vec3(0.74, 0.76, 0.82), vec3(0.92, 0.82, 0.7), vWarm);
  gl_FragColor = vec4(col, a * a * vAlpha);
}
`

function buildDust(): Points {
  const pos = new Float32Array(DUST_COUNT * 3)
  const dust = new Float32Array(DUST_COUNT * 4)
  for (let i = 0; i < DUST_COUNT; i++) {
    const u = Math.random() * 2 - 1
    const th = Math.random() * Math.PI * 2
    const s = Math.sqrt(1 - u * u)
    const r = Math.cbrt(DUST_INNER ** 3 + Math.random() * (DUST_OUTER ** 3 - DUST_INNER ** 3))
    pos[i * 3] = r * s * Math.cos(th)
    pos[i * 3 + 1] = r * u
    pos[i * 3 + 2] = r * s * Math.sin(th)
    dust[i * 4] = 0.25 + 0.5 * Math.random() ** 2
    dust[i * 4 + 1] = Math.random()
    dust[i * 4 + 2] = Math.random() < 0.4 ? 1 : 0
  }
  const geometry = new BufferGeometry()
  geometry.setAttribute('position', new BufferAttribute(pos, 3))
  geometry.setAttribute('aDust', new BufferAttribute(dust, 4))
  const material = new ShaderMaterial({
    uniforms: {
      uTime: sharedUniforms.uTime,
      uReduced: sharedUniforms.uReduced,
      uScale: sharedUniforms.uScale,
    },
    vertexShader: DUST_VERT,
    fragmentShader: DUST_FRAG,
    transparent: true,
    depthWrite: false,
  })
  const points = new Points(geometry, material)
  points.frustumCulled = false
  return points
}

function buildWisps() {
  const uniforms = {
    uMap: { value: null as Texture | null },
    uGain: { value: 0 },
    uTint: { value: new Color().setStyle('#b4c4ee', LinearSRGBColorSpace) },
    uTime: sharedUniforms.uTime,
    uReduced: sharedUniforms.uReduced,
  }
  const material = new ShaderMaterial({
    uniforms,
    vertexShader: WISP_VERT,
    fragmentShader: WISP_FRAG,
    side: BackSide,
    blending: AdditiveBlending,
    transparent: true,
    depthTest: false,
    depthWrite: false,
  })
  const mesh = new Mesh(new SphereGeometry(WISP_RADIUS, 32, 16), material)
  mesh.renderOrder = -0.5
  mesh.frustumCulled = false
  mesh.visible = false
  return mesh
}

/**
 * Depth layers between the camera-locked nebula and the data: wisps painted on a world-fixed
 * sphere and sparse dust specks, so orbiting shifts them against the far haze.
 */
export function NearSky() {
  const { group, wisps, dust } = useMemo(() => {
    const wisps = buildWisps()
    const dust = buildDust()
    const group = new Group()
    group.add(wisps, dust)
    return { group, wisps, dust }
  }, [])

  useEffect(() => {
    const material = wisps.material as ShaderMaterial
    let live = true
    const tex = new TextureLoader().load(
      WISPS_URL,
      () => {
        if (!live) return
        material.uniforms.uMap.value = tex
        wisps.visible = true
      },
      undefined,
      () => console.warn(`NearSky: could not load ${WISPS_URL}; the wisps are skipped`),
    )
    tex.colorSpace = LinearSRGBColorSpace
    tex.wrapS = RepeatWrapping
    tex.wrapT = ClampToEdgeWrapping
    tex.generateMipmaps = false
    tex.minFilter = LinearFilter
    return () => {
      live = false
      tex.dispose()
    }
  }, [wisps])

  useEffect(
    () => () => {
      wisps.geometry.dispose()
      ;(wisps.material as ShaderMaterial).dispose()
      dust.geometry.dispose()
      ;(dust.material as ShaderMaterial).dispose()
    },
    [wisps, dust],
  )

  useFrame((_, dt) => {
    if (!wisps.visible) return
    const gain = (wisps.material as ShaderMaterial).uniforms.uGain
    gain.value = runtime.reducedMotion
      ? WISP_GAIN
      : Math.min(WISP_GAIN, gain.value + (WISP_GAIN * Math.min(dt, 0.1)) / WISP_FADE_IN)
  })

  return <primitive object={group} />
}
