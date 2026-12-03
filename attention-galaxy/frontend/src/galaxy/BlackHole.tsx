import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import {
  ClampToEdgeWrapping,
  CustomBlending,
  Float32BufferAttribute,
  BufferGeometry,
  LinearFilter,
  LinearSRGBColorSpace,
  Mesh,
  OneFactor,
  OneMinusSrcAlphaFactor,
  RepeatWrapping,
  ShaderMaterial,
  TextureLoader,
  Vector3,
  type Texture,
} from 'three'
import { useFeed } from '../net/hooks'
import type { StatusMessage } from '../net/types'
import { GAIN as NEBULA_GAIN, NEBULA_URL } from './Backdrop'
import { loadDataTexture } from './bakedTexture'
import { runtime } from './runtime'
import { sharedUniforms } from './uniforms'

const DISK_URL = `${import.meta.env.BASE_URL}accretion-disk.png`
const CENTER = new Vector3(420, 245, -690)
const SCHWARZSCHILD_RADIUS = 10
const DISK_INNER = 3
const DISK_OUTER = 12
const LENS_RADIUS = 16
const DISK_NORMAL = new Vector3(0.05, 1, 0.3).normalize()
const MARCH_STEPS = 72
const IDLE_DRIVE = 0.25
const FULL_DRIVE_DUST_RATE = 15
const STALE_AFTER_MS = 6000
const DRIVE_EASE_S = 3
const FADE_IN_S = 2.5
const NEAR_HIDE = 450
const NEAR_SHOW = 650

const VERT = `
uniform vec3 uCenter;
uniform float uHalfSize;
varying vec3 vWorld;
void main() {
  vec3 right = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]);
  vec3 up = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
  vWorld = uCenter + (right * position.x + up * position.y) * uHalfSize;
  gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);
}
`

const FRAG = `
uniform sampler2D uDisk;
uniform sampler2D uSky;
uniform vec3 uCenter;
uniform vec3 uAxisX;
uniform vec3 uAxisY;
uniform vec3 uAxisZ;
uniform float uRs;
uniform float uTime;
uniform float uReduced;
uniform float uDrive;
uniform float uFade;
uniform float uSkyGain;
uniform vec3 uSkyBase;
varying vec3 vWorld;
const float PI = 3.141592653589793;
const float LENS = ${LENS_RADIUS.toFixed(1)};
const float DISK_IN = ${DISK_INNER.toFixed(1)};
const float DISK_OUT = ${DISK_OUTER.toFixed(1)};
const float TEX_INNER = ${(DISK_INNER / DISK_OUTER).toFixed(4)};
const float CYCLE = 7.0;

vec3 toLocal(vec3 v) {
  return vec3(dot(v, uAxisX), dot(v, uAxisY), dot(v, uAxisZ));
}

vec3 toWorld(vec3 v) {
  return uAxisX * v.x + uAxisY * v.y + uAxisZ * v.z;
}

float hash13(vec3 p) {
  p = fract(p * 0.1031);
  p += dot(p, p.zyx + 31.32);
  return fract((p.x + p.y) * p.z);
}

vec3 skyLight(vec3 d) {
  vec2 uv = vec2(atan(d.z, d.x) / (2.0 * PI) + 0.5, asin(clamp(d.y, -1.0, 1.0)) / PI + 0.5);
  vec3 haze = uSkyBase + texture2D(uSky, uv).rgb * uSkyGain;
  vec3 q = d * 150.0;
  vec3 cell = floor(q);
  float pick = hash13(cell);
  vec3 offset = fract(q) - 0.5;
  float star = step(0.9965, pick) * smoothstep(0.32, 0.0, length(offset)) * (0.35 + 0.65 * fract(pick * 97.0));
  vec3 tint = mix(vec3(0.70, 0.78, 1.0), vec3(1.0, 0.86, 0.72), step(0.8, fract(pick * 31.0)));
  return haze + tint * star * 0.8;
}

vec4 diskSample(vec3 hit, vec3 travel) {
  float radius = length(hit.xz);
  float angle = atan(hit.z, hit.x);
  float omega = (0.55 + 0.9 * uDrive) * 1.7 / pow(radius, 1.5);
  float clock = uReduced > 0.5 ? 0.0 : uTime / CYCLE;
  float phaseA = fract(clock);
  float phaseB = fract(clock + 0.5);
  float weightA = 1.0 - abs(1.0 - 2.0 * phaseA);
  float v = (radius / DISK_OUT - TEX_INNER) / (1.0 - TEX_INNER);
  float uA = (angle - omega * CYCLE * (phaseA - 0.5)) / (2.0 * PI);
  float uB = (angle - omega * CYCLE * (phaseB - 0.5)) / (2.0 * PI);
  vec3 data = mix(texture2D(uDisk, vec2(uB, v)).rgb, texture2D(uDisk, vec2(uA, v)).rgb, weightA);
  float edge = smoothstep(DISK_IN, DISK_IN + 0.6, radius) * (1.0 - smoothstep(DISK_OUT - 3.5, DISK_OUT, radius));
  vec3 orbit = normalize(vec3(-hit.z, 0.0, hit.x));
  float beta = sqrt(0.5 / max(radius - 1.0, 0.5));
  float gamma = inversesqrt(1.0 - beta * beta);
  float cosine = dot(orbit, -normalize(travel));
  float shift = sqrt(1.0 - 1.0 / radius) / (gamma * (1.0 - beta * cosine));
  float heat = pow(DISK_IN / radius, 1.6);
  float glow = data.r * heat * pow(shift, 3.0) * edge * (0.45 + 0.55 * uDrive);
  vec3 hot = vec3(0.92, 0.95, 1.0);
  vec3 warm = vec3(1.0, 0.86, 0.68);
  vec3 cool = vec3(0.62, 0.34, 0.26);
  vec3 tint = shift > 1.0 ? mix(warm, hot, clamp((shift - 1.0) * 2.5, 0.0, 1.0)) : mix(cool, warm, clamp(shift * 1.6 - 0.6, 0.0, 1.0));
  tint = mix(tint, hot, heat * 0.5);
  float opacity = clamp(data.g * 1.25 * edge, 0.0, 0.92);
  return vec4(tint * glow * 2.3, opacity);
}

void main() {
  float near = smoothstep(${NEAR_HIDE.toFixed(1)}, ${NEAR_SHOW.toFixed(1)}, distance(cameraPosition, uCenter));
  if (near < 0.01) discard;
  vec3 ro = toLocal(cameraPosition - uCenter) / uRs;
  vec3 rd = normalize(toLocal(vWorld - cameraPosition));
  float b = dot(ro, rd);
  float c = dot(ro, ro) - LENS * LENS;
  float h = b * b - c;
  if (h <= 0.0 || b > 0.0) discard;
  float impact = length(cross(ro, rd));
  vec3 p = ro + rd * (-b - sqrt(h));
  vec3 v = rd;
  vec3 spin = cross(p, v);
  float h2 = dot(spin, spin);
  vec3 light = vec3(0.0);
  float through = 1.0;
  bool captured = false;
  for (int i = 0; i < ${MARCH_STEPS}; i++) {
    float r2 = dot(p, p);
    float r = sqrt(r2);
    if (r < 1.0) { captured = true; break; }
    if (r > LENS + 0.01 && dot(p, v) > 0.0) break;
    float dt = clamp(0.09 * r * r / (r + 1.5), 0.03, 1.4);
    vec3 prev = p;
    v += -1.5 * h2 * p / (r2 * r2 * r) * dt;
    p += v * dt;
    if (prev.y * p.y < 0.0) {
      vec3 hit = mix(prev, p, prev.y / (prev.y - p.y));
      float rh = length(hit.xz);
      if (rh > DISK_IN && rh < DISK_OUT) {
        vec4 s = diskSample(hit, v);
        light += through * s.rgb;
        through *= 1.0 - s.a;
        if (through < 0.02) break;
      }
    }
    if (i == ${MARCH_STEPS - 1}) captured = r < 3.0;
  }
  float cover = 1.0 - smoothstep(4.5, 11.0, impact);
  vec3 behind = captured ? vec3(0.0) : skyLight(normalize(toWorld(v)));
  float keep = captured ? 0.0 : through * (1.0 - cover);
  vec3 rgb = light + (captured ? 0.0 : through * cover) * behind;
  float alpha = 1.0 - keep;
  gl_FragColor = vec4(rgb, alpha) * uFade * near;
}
`

function driveFor(status: StatusMessage): number {
  const b = status.sources?.bluesky
  const w = status.sources?.wikipedia
  const rate = (b?.connected ? b.rate : 0) + (w?.connected ? w.rate : 0)
  const dust = rate * (status.unassigned_share ?? 0.97)
  if (!(dust > 0)) return IDLE_DRIVE
  return IDLE_DRIVE + (1 - IDLE_DRIVE) * (1 - Math.exp(-dust / FULL_DRIVE_DUST_RATE))
}

function diskBasis(): [Vector3, Vector3, Vector3] {
  const y = DISK_NORMAL.clone()
  const x = new Vector3(1, 0, 0).sub(y.clone().multiplyScalar(y.x)).normalize()
  const z = new Vector3().crossVectors(x, y)
  return [x, y, z]
}

export function BlackHole() {
  const feed = useFeed()
  const { mesh, material, state } = useMemo(() => {
    const geometry = new BufferGeometry()
    geometry.setAttribute('position', new Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3))
    geometry.setIndex([0, 1, 2, 0, 2, 3])
    const [axisX, axisY, axisZ] = diskBasis()
    const mat = new ShaderMaterial({
      uniforms: {
        uDisk: { value: null as Texture | null },
        uSky: { value: null as Texture | null },
        uCenter: { value: CENTER },
        uHalfSize: { value: LENS_RADIUS * SCHWARZSCHILD_RADIUS * 1.12 },
        uAxisX: { value: axisX },
        uAxisY: { value: axisY },
        uAxisZ: { value: axisZ },
        uRs: { value: SCHWARZSCHILD_RADIUS },
        uTime: sharedUniforms.uTime,
        uReduced: sharedUniforms.uReduced,
        uDrive: { value: IDLE_DRIVE },
        uFade: { value: 0 },
        uSkyGain: { value: NEBULA_GAIN },
        uSkyBase: { value: new Vector3(5 / 255, 6 / 255, 10 / 255) },
      },
      vertexShader: VERT,
      fragmentShader: FRAG,
      transparent: true,
      depthWrite: false,
      blending: CustomBlending,
      blendSrc: OneFactor,
      blendDst: OneMinusSrcAlphaFactor,
      premultipliedAlpha: true,
    })
    const m = new Mesh(geometry, mat)
    m.renderOrder = -0.42
    m.frustumCulled = false
    m.visible = false
    return { mesh: m, material: mat, state: { goal: IDLE_DRIVE, ready: 0 } }
  }, [])

  useEffect(() => {
    const markReady = () => {
      state.ready += 1
    }
    const disposeDisk = loadDataTexture('BlackHole', DISK_URL, (texture) => {
      texture.wrapS = RepeatWrapping
      texture.wrapT = ClampToEdgeWrapping
      texture.generateMipmaps = false
      texture.minFilter = LinearFilter
      texture.needsUpdate = true
      material.uniforms.uDisk.value = texture
      markReady()
    })
    let live = true
    const sky = new TextureLoader().load(
      NEBULA_URL,
      () => {
        if (!live) return
        material.uniforms.uSky.value = sky
        markReady()
      },
      undefined,
      () => console.warn(`BlackHole: could not load ${NEBULA_URL}; nothing is drawn`),
    )
    sky.colorSpace = LinearSRGBColorSpace
    sky.wrapS = RepeatWrapping
    sky.wrapT = ClampToEdgeWrapping
    sky.generateMipmaps = false
    sky.minFilter = LinearFilter
    return () => {
      live = false
      state.ready = 0
      mesh.visible = false
      material.uniforms.uDisk.value = null
      material.uniforms.uSky.value = null
      disposeDisk()
      sky.dispose()
    }
  }, [material, mesh, state])

  useEffect(() => {
    let receivedAt = 0
    const apply = (status: StatusMessage | null) => {
      if (!status) return
      receivedAt = performance.now()
      state.goal = driveFor(status)
    }
    apply(feed.lastStatus)
    const off = feed.status.on(apply)
    const watchdog = window.setInterval(() => {
      if (performance.now() - receivedAt > STALE_AFTER_MS) state.goal = IDLE_DRIVE
    }, 1000)
    return () => {
      off()
      window.clearInterval(watchdog)
    }
  }, [feed, state])

  useFrame(({ camera }, delta) => {
    if (state.ready < 2) return
    mesh.visible = camera.position.distanceTo(CENTER) > NEAR_HIDE
    const dt = Math.min(delta, 0.1)
    const drive = material.uniforms.uDrive
    drive.value += (state.goal - drive.value) * (1 - Math.exp(-dt / DRIVE_EASE_S))
    const fade = material.uniforms.uFade
    fade.value = runtime.reducedMotion ? 1 : Math.min(1, fade.value + dt / FADE_IN_S)
  })

  useEffect(
    () => () => {
      mesh.geometry.dispose()
      material.dispose()
    },
    [mesh, material],
  )

  return <primitive object={mesh} />
}
