import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import {
  BackSide,
  LinearFilter,
  LinearSRGBColorSpace,
  Mesh,
  RepeatWrapping,
  ShaderMaterial,
  ClampToEdgeWrapping,
  DataTexture,
  RGBAFormat,
  SphereGeometry,
  type Texture,
  TextureLoader,
  Vector3,
} from 'three'
import { BACKDROP_FRAG, BACKDROP_VERT } from './shaders'
import { runtime } from './runtime'
import { sharedUniforms } from './uniforms'

/** `?bg=0` turns the nebula backdrop off, for slow machines or to compare. */
export const BACKDROP_ON = new URLSearchParams(location.search).get('bg') !== '0'

// Rendered in Blender from `assets/nebula.blend` (see `assets/README.md`). The image is stored
// bright so its 8-bit steps stay fine, and the shader scales it down to a faint haze.
export const NEBULA_URL = `${import.meta.env.BASE_URL}nebula.webp`
const FLOW_URL = `${import.meta.env.BASE_URL}nebula-flow.png`
export const GAIN = 0.14
const FADE_IN = 1.5 // seconds, so the haze settles in rather than popping on load

/**
 * The nebula behind the stars, drifting slowly along a baked flow map: an inside-out sphere that follows the camera, so the
 * image sits at infinity, sampled by view direction (no UV seam or pole pinch).
 * It draws first, with no depth test or write, and stays far below the bloom threshold.
 */
export function Backdrop() {
  const { mesh, fadeIn } = useMemo(() => {
    const uniforms = {
      uMap: { value: null as Texture | null },
      uFlow: { value: null as Texture | null },
      uTime: sharedUniforms.uTime,
      uReduced: sharedUniforms.uReduced,
      uGain: { value: 0 },
      // The clear colour #05060a, as raw display values like every other shader here.
      uBase: { value: new Vector3(5 / 255, 6 / 255, 10 / 255) },
    }
    const material = new ShaderMaterial({
      uniforms,
      vertexShader: BACKDROP_VERT,
      fragmentShader: BACKDROP_FRAG,
      side: BackSide,
      depthTest: false,
      depthWrite: false,
    })
    const m = new Mesh(new SphereGeometry(1500, 32, 16), material)
    m.renderOrder = -1
    m.frustumCulled = false
    m.visible = false
    const g = uniforms.uGain
    const fadeIn = (dt: number, reduced: boolean) => {
      // dt is clamped so a slow first frame (texture upload) doesn't skip the fade.
      g.value = reduced ? GAIN : Math.min(GAIN, g.value + (GAIN * Math.min(dt, 0.1)) / FADE_IN)
    }
    return { mesh: m, fadeIn }
  }, [])

  useEffect(() => {
    const material = mesh.material as ShaderMaterial
    let live = true
    const idleFlow = new DataTexture(new Uint8Array([128, 128, 128, 255]), 1, 1, RGBAFormat)
    idleFlow.colorSpace = LinearSRGBColorSpace
    idleFlow.needsUpdate = true
    material.uniforms.uFlow.value = idleFlow
    const flowTex = new TextureLoader().load(
      FLOW_URL,
      () => {
        if (live) material.uniforms.uFlow.value = flowTex
      },
      undefined,
      () => console.warn(`Backdrop: could not load ${FLOW_URL}; the nebula stays still`),
    )
    flowTex.colorSpace = LinearSRGBColorSpace
    flowTex.wrapS = RepeatWrapping
    flowTex.wrapT = ClampToEdgeWrapping
    flowTex.generateMipmaps = false
    flowTex.minFilter = LinearFilter
    const tex = new TextureLoader().load(
      NEBULA_URL,
      () => {
        if (!live) return
        material.uniforms.uMap.value = tex
        mesh.visible = true
      },
      undefined,
      () => console.warn(`Backdrop: could not load ${NEBULA_URL}; the sky stays plain`),
    )
    // The shaders write display values and the Canvas does no output encoding, so the
    // texture must not be decoded from sRGB either, or it comes out too dark.
    tex.colorSpace = LinearSRGBColorSpace
    tex.wrapS = RepeatWrapping // the view-direction lookup wraps across the left/right edge
    tex.generateMipmaps = false // always magnified at this size, and mips would show the seam
    tex.minFilter = LinearFilter
    tex.wrapT = ClampToEdgeWrapping
    return () => {
      live = false
      tex.dispose()
      flowTex.dispose()
      idleFlow.dispose()
    }
  }, [mesh])

  useEffect(
    () => () => {
      mesh.geometry.dispose()
      ;(mesh.material as ShaderMaterial).dispose()
    },
    [mesh],
  )

  useFrame(({ camera }, dt) => {
    // Only keeps the sphere inside the far plane; the lookup itself uses cameraPosition.
    mesh.position.copy(camera.position)
    if (!mesh.visible) return
    fadeIn(dt, runtime.reducedMotion)
  })

  return <primitive object={mesh} />
}
