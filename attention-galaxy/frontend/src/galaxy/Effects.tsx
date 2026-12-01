import { useEffect, useRef } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { BloomEffect, EffectComposer, EffectPass, RenderPass, VignetteEffect } from 'postprocessing'
import { HalfFloatType } from 'three'

/** `?fx=0` turns post-processing off, for slow machines or to compare. */
export const EFFECTS_ON = new URLSearchParams(location.search).get('fx') !== '0'

/**
 * Bloom and a soft vignette in one extra full-screen pass.
 *
 * The scene's shaders write display-ready (sRGB) values, so the Canvas runs with
 * `linear flat`: no output encoding or tone mapping is applied on top, and the
 * composer passes those values through unchanged apart from the glow it adds.
 * Rendering at priority 1 takes over from r3f's own render call.
 */
export function Effects() {
  const gl = useThree((s) => s.gl)
  const scene = useThree((s) => s.scene)
  const camera = useThree((s) => s.camera)
  const width = useThree((s) => s.size.width)
  const height = useThree((s) => s.size.height)
  const dpr = useThree((s) => s.viewport.dpr)
  const composer = useRef<EffectComposer | null>(null)

  // Built and disposed in the same effect, so a StrictMode remount gets a fresh composer.
  useEffect(() => {
    // Half float keeps dense additive clusters above 1.0, which is what the bloom threshold keys on.
    const c = new EffectComposer(gl, { frameBufferType: HalfFloatType })
    c.addPass(new RenderPass(scene, camera))
    const bloom = new BloomEffect({
      mipmapBlur: true,
      luminanceThreshold: 0.32,
      luminanceSmoothing: 0.35,
      intensity: 1.35,
      radius: 0.72,
      levels: 6,
    })
    const vignette = new VignetteEffect({ offset: 0.32, darkness: 0.6 })
    const pass = new EffectPass(camera, bloom, vignette)
    // The bloom's faint wide tails over a near-black sky band into visible 1/255 steps without dithering.
    pass.dithering = true
    c.addPass(pass)
    composer.current = c
    return () => {
      composer.current = null
      c.dispose()
    }
  }, [gl, scene, camera])

  // The composer sizes its buffers from the renderer's drawing buffer, so it must follow
  // pixel-ratio changes too, not only CSS size.
  useEffect(() => {
    composer.current?.setSize(width, height, false)
  }, [gl, scene, camera, width, height, dpr])

  useFrame((_state, dt) => {
    if (composer.current) composer.current.render(dt)
    else gl.render(scene, camera) // priority 1 suppresses r3f's own render, so never skip a frame
  }, 1)
  return null
}
