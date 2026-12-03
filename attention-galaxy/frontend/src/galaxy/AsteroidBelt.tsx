import { useEffect, useMemo } from 'react'
import {
  BufferAttribute,
  BufferGeometry,
  Group,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  Mesh,
  MathUtils,
  ShaderMaterial,
} from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { sharedUniforms } from './uniforms'

const ROCKS_URL = `${import.meta.env.BASE_URL}rocks.glb`
const ROCK_COUNT = 2000
const RING_RADIUS = 610
const RING_SPREAD = 28
const RING_HEIGHT = 20
const RING_TILT_X = MathUtils.degToRad(12)
const RING_TILT_Z = MathUtils.degToRad(5)
const OUTER_PERIOD_SECONDS = 420
const FADE_NEAR = 22
const FADE_FAR = 60

const VERT = `
  attribute vec4 aOrbit;
  attribute vec4 aTumble;
  uniform float uTime;
  uniform float uReduced;
  uniform float uOuterRate;
  uniform float uRingRadius;
  uniform float uFadeNear;
  uniform float uFadeFar;
  varying vec3 vNormal;
  varying vec3 vToCentre;
  varying vec3 vToCamera;
  varying float vShade;

  vec3 rotateAbout(vec3 v, vec3 axis, float angle) {
    float c = cos(angle);
    float s = sin(angle);
    return v * c + cross(axis, v) * s + axis * dot(axis, v) * (1.0 - c);
  }

  void main() {
    float t = uTime * (1.0 - uReduced);
    float radius = aOrbit.y;
    float angle = aOrbit.x + t * uOuterRate * pow(radius / uRingRadius, -1.5);
    vec3 centre = vec3(cos(angle) * radius, aOrbit.z, sin(angle) * radius);
    float spin = aOrbit.x * 7.0 + t * aTumble.w;
    vec3 axis = normalize(aTumble.xyz);
    vec3 centreWorld = (modelMatrix * vec4(centre, 1.0)).xyz;
    float fade = smoothstep(uFadeNear, uFadeFar, distance(centreWorld, cameraPosition));
    float size = aOrbit.w * fade;
    vec3 local = rotateAbout(position, axis, spin) * size;
    vec4 world = modelMatrix * vec4(centre + local, 1.0);
    vNormal = normalize(mat3(modelMatrix) * rotateAbout(normal, axis, spin));
    vToCentre = normalize(-centreWorld);
    vToCamera = normalize(cameraPosition - world.xyz);
    vShade = fract(aOrbit.x * 13.37);
    gl_Position = projectionMatrix * viewMatrix * world;
  }
`

const FRAG = `
  varying vec3 vNormal;
  varying vec3 vToCentre;
  varying vec3 vToCamera;
  varying float vShade;

  void main() {
    vec3 n = normalize(vNormal);
    float key = max(dot(n, vToCentre), 0.0);
    float rim = pow(1.0 - max(dot(n, vToCamera), 0.0), 3.0);
    vec3 albedo = mix(vec3(0.17, 0.15, 0.13), vec3(0.125, 0.118, 0.115), vShade);
    vec3 colour = albedo * (0.14 + 0.8 * key) + vec3(0.30, 0.40, 0.55) * rim * 0.07;
    gl_FragColor = vec4(colour, 1.0);
  }
`

function seededRandom(seed: number): () => number {
  let state = seed >>> 0
  return () => {
    state = (state + 0x6d2b79f5) >>> 0
    let t = state
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function gaussian(random: () => number): number {
  return (random() + random() + random() - 1.5) / 0.5
}

function rockSize(random: () => number): number {
  const roll = random()
  if (roll > 0.97) return 11 + random() * 6
  if (roll > 0.8) return 6 + random() * 3
  return 3 + random() * 2.5
}

function packVec3(source: BufferGeometry, name: string): BufferAttribute {
  const attribute = source.getAttribute(name)
  const index = source.getIndex()
  const count = index ? index.count : attribute.count
  const packed = new Float32Array(count * 3)
  for (let i = 0; i < count; i++) {
    const v = index ? index.getX(i) : i
    packed[i * 3] = attribute.getX(v)
    packed[i * 3 + 1] = attribute.getY(v)
    packed[i * 3 + 2] = attribute.getZ(v)
  }
  return new BufferAttribute(packed, 3)
}

function buildInstanced(source: BufferGeometry, count: number, random: () => number) {
  const geometry = new InstancedBufferGeometry()
  geometry.setAttribute('position', packVec3(source, 'position'))
  geometry.setAttribute('normal', packVec3(source, 'normal'))
  geometry.instanceCount = count
  const orbit = new Float32Array(count * 4)
  const tumble = new Float32Array(count * 4)
  for (let i = 0; i < count; i++) {
    const o = i * 4
    orbit[o] = random() * Math.PI * 2
    orbit[o + 1] = RING_RADIUS + gaussian(random) * RING_SPREAD
    orbit[o + 2] = gaussian(random) * RING_HEIGHT
    orbit[o + 3] = rockSize(random)
    const theta = random() * Math.PI * 2
    const z = random() * 2 - 1
    const flat = Math.sqrt(1 - z * z)
    tumble[o] = flat * Math.cos(theta)
    tumble[o + 1] = z
    tumble[o + 2] = flat * Math.sin(theta)
    tumble[o + 3] = (random() < 0.5 ? -1 : 1) * (0.05 + random() * 0.35)
  }
  geometry.setAttribute('aOrbit', new InstancedBufferAttribute(orbit, 4))
  geometry.setAttribute('aTumble', new InstancedBufferAttribute(tumble, 4))
  return geometry
}

export function AsteroidBelt() {
  const { group, material } = useMemo(() => {
    const material = new ShaderMaterial({
      uniforms: {
        uTime: sharedUniforms.uTime,
        uReduced: sharedUniforms.uReduced,
        uOuterRate: { value: (Math.PI * 2) / OUTER_PERIOD_SECONDS },
        uRingRadius: { value: RING_RADIUS },
        uFadeNear: { value: FADE_NEAR },
        uFadeFar: { value: FADE_FAR },
      },
      vertexShader: VERT,
      fragmentShader: FRAG,
    })
    const group = new Group()
    group.rotation.set(RING_TILT_X, 0, RING_TILT_Z)
    group.visible = false
    return { group, material }
  }, [])

  useEffect(() => {
    let live = true
    const loaded: BufferGeometry[] = []
    new GLTFLoader().load(
      ROCKS_URL,
      (gltf) => {
        if (!live) return
        const sources: BufferGeometry[] = []
        gltf.scene.traverse((node) => {
          if ((node as Mesh).isMesh) sources.push((node as Mesh).geometry)
        })
        if (sources.length === 0) {
          console.warn(`AsteroidBelt: no meshes in ${ROCKS_URL}; the belt is skipped`)
          return
        }
        const random = seededRandom(20240611)
        const perVariant = Math.floor(ROCK_COUNT / sources.length)
        for (const source of sources) {
          const geometry = buildInstanced(source, perVariant, random)
          loaded.push(geometry)
          const mesh = new Mesh(geometry, material)
          mesh.frustumCulled = false
          group.add(mesh)
        }
        group.visible = true
        gltf.scene.traverse((node) => {
          const mesh = node as Mesh
          if (mesh.isMesh) mesh.geometry.dispose()
        })
      },
      undefined,
      () => console.warn(`AsteroidBelt: could not load ${ROCKS_URL}; the belt is skipped`),
    )
    return () => {
      live = false
      for (const geometry of loaded) geometry.dispose()
      group.clear()
    }
  }, [group, material])

  useEffect(() => () => material.dispose(), [material])

  return <primitive object={group} />
}
