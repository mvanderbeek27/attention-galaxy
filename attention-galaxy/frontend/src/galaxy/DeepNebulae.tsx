import { useEffect, useMemo } from 'react'
import {
  AddEquation,
  Color,
  CustomBlending,
  DoubleSide,
  Euler,
  Float32BufferAttribute,
  BufferGeometry,
  LinearFilter,
  LinearSRGBColorSpace,
  Matrix3,
  Matrix4,
  Mesh,
  OneFactor,
  OneMinusSrcAlphaFactor,
  ShaderMaterial,
  Vector3,
} from 'three'
import { SECONDS_PER_TURN, TWO_PI, loadDataTexture } from './bakedTexture'
import { sharedUniforms } from './uniforms'

const GRID = 8
const EMISSION_GAIN = 0.5
const DUST_STRENGTH = 0.7
const SPIN_SECONDS = SECONDS_PER_TURN * 3

const ROSE = ['#b8687e', '#c98a76'] as const
const TEAL = ['#4d98a0', '#6fa6a2'] as const
const VIOLET = ['#8672b8', '#a98ab0'] as const
const SMOKE = ['#6d6584', '#c98a76'] as const

interface NebulaSpec {
  url: string
  direction: [number, number, number]
  distance: number
  size: number
  tilt: [number, number, number]
  tints: readonly [string, string]
  gain: number
  dust: number
}

const BASE = import.meta.env.BASE_URL

const NEBULAE: NebulaSpec[] = [
  {
    url: `${BASE}nebula3d-1.webp`,
    direction: [0.05, 0.3, -0.95],
    distance: 820,
    size: 380,
    tilt: [0.5, 0.4, 0.2],
    tints: [TEAL[0], ROSE[1]],
    gain: 0.7,
    dust: 0.6,
  },
  {
    url: `${BASE}nebula3d-0.webp`,
    direction: [0.55, -0.1, 0.83],
    distance: 780,
    size: 400,
    tilt: [0.7, 0.2, -0.5],
    tints: [VIOLET[0], ROSE[1]],
    gain: 1,
    dust: 0.7,
  },
  {
    url: `${BASE}nebula3d-2.webp`,
    direction: [-0.55, -0.35, 0.75],
    distance: 760,
    size: 360,
    tilt: [-0.2, 0.9, 0.1],
    tints: SMOKE,
    gain: 1,
    dust: 0.9,
  },
]

const VERT = `
uniform vec3 uCenter;
uniform float uSize;
uniform float uAngle;
uniform mat3 uOrient;
varying vec2 vCorner;
varying vec3 vDirection;
varying vec3 vRight;
varying vec3 vUp;
varying float vFade;
void main() {
  vec3 toCamera = cameraPosition - uCenter;
  vec3 direction = normalize(toCamera);
  vec3 cameraUp = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
  vec3 right = normalize(cross(cameraUp, direction));
  vec3 up = cross(direction, right);
  float c = cos(uAngle);
  float s = sin(uAngle);
  mat3 spin = mat3(c, 0.0, -s, 0.0, 1.0, 0.0, s, 0.0, c);
  mat3 toLocal = transpose(uOrient * spin);
  vDirection = toLocal * direction;
  vRight = toLocal * right;
  vUp = toLocal * up;
  vCorner = position.xy;
  vFade = smoothstep(0.3 * uSize, 0.85 * uSize, length(toCamera));
  vec3 world = uCenter + (right * position.x + up * position.y) * uSize * 0.5;
  gl_Position = projectionMatrix * viewMatrix * vec4(world, 1.0);
}
`

const FRAG = `
uniform sampler2D uMap;
uniform vec3 uCool;
uniform vec3 uWarm;
uniform vec2 uParams;
varying vec2 vCorner;
varying vec3 vDirection;
varying vec3 vRight;
varying vec3 vUp;
varying float vFade;
const float GRID = ${GRID}.0;

vec3 decodeView(vec2 cell) {
  vec2 e = (cell + 0.5) / GRID * 2.0 - 1.0;
  float z = 1.0 - abs(e.x) - abs(e.y);
  if (z < 0.0) e = (1.0 - abs(e.yx)) * vec2(e.x < 0.0 ? -1.0 : 1.0, e.y < 0.0 ? -1.0 : 1.0);
  return normalize(vec3(e.x, z, e.y));
}

vec2 wrapCell(vec2 cell) {
  if (cell.x < 0.0 || cell.x > GRID - 1.0) cell = vec2(clamp(cell.x, 0.0, GRID - 1.0), GRID - 1.0 - cell.y);
  if (cell.y < 0.0 || cell.y > GRID - 1.0) cell = vec2(GRID - 1.0 - cell.x, clamp(cell.y, 0.0, GRID - 1.0));
  return cell;
}

vec3 sampleView(vec2 cell, vec3 offset) {
  cell = wrapCell(cell);
  vec3 d = decodeView(cell);
  vec3 axis = abs(d.y) > 0.999 ? vec3(0.0, 0.0, -1.0) : vec3(0.0, 1.0, 0.0);
  vec3 up = normalize(axis - d * dot(d, axis));
  vec3 right = cross(up, d);
  vec2 local = clamp(vec2(dot(offset, right), dot(offset, up)) * 0.5 + 0.5, 0.0, 1.0);
  return texture2D(uMap, (cell + local) / GRID).rgb;
}

void main() {
  vec3 n = normalize(vDirection);
  vec3 s = n / (abs(n.x) + abs(n.y) + abs(n.z));
  vec2 oct = s.xz;
  if (s.y < 0.0) oct = (1.0 - abs(s.zx)) * vec2(s.x < 0.0 ? -1.0 : 1.0, s.z < 0.0 ? -1.0 : 1.0);
  vec2 grid = (oct * 0.5 + 0.5) * GRID - 0.5;
  vec2 cell = floor(grid);
  vec2 f = grid - cell;
  vec3 offset = vRight * vCorner.x + vUp * vCorner.y;
  vec3 data;
  if (f.x + f.y <= 1.0) {
    data = sampleView(cell, offset) * (1.0 - f.x - f.y)
      + sampleView(cell + vec2(1.0, 0.0), offset) * f.x
      + sampleView(cell + vec2(0.0, 1.0), offset) * f.y;
  } else {
    data = sampleView(cell + vec2(1.0, 1.0), offset) * (f.x + f.y - 1.0)
      + sampleView(cell + vec2(1.0, 0.0), offset) * (1.0 - f.y)
      + sampleView(cell + vec2(0.0, 1.0), offset) * (1.0 - f.x);
  }
  float warmth = clamp(data.b / max(data.r, 0.02), 0.0, 1.0);
  vec3 light = mix(uCool, uWarm, warmth) * data.r * uParams.x * vFade;
  gl_FragColor = vec4(light, clamp(data.g * uParams.y * vFade, 0.0, 1.0));
}
`

function buildGeometry(): BufferGeometry {
  const geometry = new BufferGeometry()
  geometry.setAttribute('position', new Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3))
  geometry.setIndex([0, 1, 2, 0, 2, 3])
  return geometry
}

function buildMaterial(spec: NebulaSpec): ShaderMaterial {
  const center = new Vector3(...spec.direction).normalize().multiplyScalar(spec.distance)
  const orient = new Matrix3().setFromMatrix4(new Matrix4().makeRotationFromEuler(new Euler(...spec.tilt)))
  return new ShaderMaterial({
    uniforms: {
      uMap: { value: null },
      uCenter: { value: center },
      uSize: { value: spec.size },
      uAngle: { value: 0 },
      uOrient: { value: orient },
      uCool: { value: new Color().setStyle(spec.tints[0], LinearSRGBColorSpace) },
      uWarm: { value: new Color().setStyle(spec.tints[1], LinearSRGBColorSpace) },
      uParams: { value: [spec.gain * EMISSION_GAIN, spec.dust * DUST_STRENGTH] },
    },
    vertexShader: VERT,
    fragmentShader: FRAG,
    transparent: true,
    depthWrite: false,
    side: DoubleSide,
    blending: CustomBlending,
    blendEquation: AddEquation,
    blendSrc: OneFactor,
    blendDst: OneMinusSrcAlphaFactor,
    blendSrcAlpha: OneFactor,
    blendDstAlpha: OneMinusSrcAlphaFactor,
  })
}

export function DeepNebulae() {
  const meshes = useMemo(() => {
    const geometry = buildGeometry()
    return NEBULAE.map((spec) => {
      const mesh = new Mesh(geometry, buildMaterial(spec))
      mesh.renderOrder = -0.4
      mesh.frustumCulled = false
      mesh.visible = false
      mesh.onBeforeRender = () => {
        const material = mesh.material as ShaderMaterial
        material.uniforms.uAngle.value =
          sharedUniforms.uReduced.value > 0.5 ? 0 : ((sharedUniforms.uTime.value * TWO_PI) / SPIN_SECONDS) % TWO_PI
      }
      return mesh
    })
  }, [])

  useEffect(() => {
    const stops = meshes.map((mesh, i) =>
      loadDataTexture('DeepNebulae', NEBULAE[i].url, (texture) => {
        texture.generateMipmaps = false
        texture.minFilter = LinearFilter
        texture.needsUpdate = true
        ;(mesh.material as ShaderMaterial).uniforms.uMap.value = texture
        mesh.visible = true
      }),
    )
    return () => {
      stops.forEach((stop) => stop())
      meshes.forEach((mesh) => {
        mesh.visible = false
      })
    }
  }, [meshes])

  useEffect(
    () => () => {
      meshes[0].geometry.dispose()
      meshes.forEach((mesh) => (mesh.material as ShaderMaterial).dispose())
    },
    [meshes],
  )

  return (
    <>
      {meshes.map((mesh) => (
        <primitive key={mesh.id} object={mesh} />
      ))}
    </>
  )
}
