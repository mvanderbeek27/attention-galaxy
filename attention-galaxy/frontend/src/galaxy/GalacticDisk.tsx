import { useEffect, useMemo } from 'react'
import {
  AdditiveBlending,
  Color,
  DoubleSide,
  LinearSRGBColorSpace,
  Mesh,
  PlaneGeometry,
  ShaderMaterial,
  Vector2,
} from 'three'
import { SECONDS_PER_TURN, TWO_PI, loadDataTexture } from './bakedTexture'
import { sharedUniforms } from './uniforms'

const DISK_URL = `${import.meta.env.BASE_URL}galactic-disk.webp`
const DISK_RADIUS = 260
const ARM_GAIN = 0.17
const BULGE_GAIN = 0.1

const VERT = `
varying vec2 vPlane;
varying float vFacing;
void main() {
  vPlane = position.xy / ${DISK_RADIUS.toFixed(1)};
  vec4 world = modelMatrix * vec4(position, 1.0);
  vFacing = abs(normalize(cameraPosition - world.xyz).y);
  gl_Position = projectionMatrix * viewMatrix * world;
}
`

const FRAG = `
uniform sampler2D uMap;
uniform float uTime;
uniform float uReduced;
uniform vec3 uArm;
uniform vec3 uBulge;
uniform vec2 uGain;
varying vec2 vPlane;
varying float vFacing;
void main() {
  float radius = length(vPlane);
  if (radius > 1.0) discard;
  float clock = uReduced > 0.5 ? 0.0 : uTime;
  float angle = clock * ${(TWO_PI / SECONDS_PER_TURN).toFixed(6)};
  float c = cos(angle);
  float s = sin(angle);
  vec2 uv = mat2(c, s, -s, c) * vPlane * 0.5 + 0.5;
  vec2 data = texture2D(uMap, uv).rg;
  float centre = 0.4 + 0.6 * smoothstep(0.0, 0.4, radius);
  float grazing = smoothstep(0.03, 0.25, vFacing);
  vec3 light = (uArm * data.r * uGain.x + uBulge * data.g * uGain.y) * centre * grazing;
  gl_FragColor = vec4(light, 1.0);
}
`

export function GalacticDisk() {
  const mesh = useMemo(() => {
    const material = new ShaderMaterial({
      uniforms: {
        uMap: { value: null },
        uTime: sharedUniforms.uTime,
        uReduced: sharedUniforms.uReduced,
        uArm: { value: new Color().setStyle('#8fa6e0', LinearSRGBColorSpace) },
        uBulge: { value: new Color().setStyle('#e6c298', LinearSRGBColorSpace) },
        uGain: { value: new Vector2(ARM_GAIN, BULGE_GAIN) },
      },
      vertexShader: VERT,
      fragmentShader: FRAG,
      transparent: true,
      depthWrite: false,
      depthTest: false,
      side: DoubleSide,
      blending: AdditiveBlending,
    })
    const m = new Mesh(new PlaneGeometry(DISK_RADIUS * 2, DISK_RADIUS * 2), material)
    m.rotation.x = -Math.PI / 2
    m.renderOrder = -0.8
    m.frustumCulled = false
    m.visible = false
    return m
  }, [])

  useEffect(
    () =>
      loadDataTexture('GalacticDisk', DISK_URL, (texture) => {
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
