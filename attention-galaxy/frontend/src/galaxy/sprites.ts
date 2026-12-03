import { LinearFilter, LinearMipmapLinearFilter, LinearSRGBColorSpace, type Texture, TextureLoader } from 'three'

/**
 * Sprite textures baked in Blender (`assets/sprites.blend`). They hold data, not colour:
 * R = body, G = hot core (galaxies add B = dust lanes). So they load with no sRGB decode. Mipmapped, because sprites
 * shrink to a few pixels.
 */
function sprite(url: string): Texture {
  const tex = new TextureLoader().load(url, undefined, undefined, () =>
    console.warn(`could not load ${url}; sprites stay blank`),
  )
  tex.colorSpace = LinearSRGBColorSpace
  tex.minFilter = LinearMipmapLinearFilter
  tex.magFilter = LinearFilter
  return tex
}

const base = import.meta.env.BASE_URL
/** Two 64 px cells side by side: Bluesky star (left), Wikipedia diamond glint (right). */
export const STAR_SPRITES = sprite(`${base}star-sprites.png`)
/** 2x2 cells of 256 px, top-left first: spiral, elliptical, barred spiral, edge-on. */
export const GALAXY_SPRITES = sprite(`${base}galaxy-sprites.png`)
/** 8x4 cells of 128 px: pulsar flipbook (16 frames, left 4 columns) and accretion disk flipbook (right 4); R body, G driven emission, B glare. */
export const GATE_SPRITES = sprite(`${base}gate-bodies.png`)
