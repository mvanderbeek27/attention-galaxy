import { LinearFilter, LinearMipmapLinearFilter, LinearSRGBColorSpace, TextureLoader, type Texture } from 'three'

export const TWO_PI = Math.PI * 2
export const SECONDS_PER_TURN = 600

export function loadDataTexture(
  label: string,
  url: string,
  onLoad: (texture: Texture) => void,
): () => void {
  let live = true
  const texture = new TextureLoader().load(
    url,
    () => {
      if (live) onLoad(texture)
    },
    undefined,
    () => console.warn(`${label}: could not load ${url}; nothing is drawn`),
  )
  texture.colorSpace = LinearSRGBColorSpace
  texture.generateMipmaps = true
  texture.minFilter = LinearMipmapLinearFilter
  texture.magFilter = LinearFilter
  texture.anisotropy = 4
  return () => {
    live = false
    texture.dispose()
  }
}
