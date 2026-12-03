import type { WireCluster } from '../net/types'

/**
 * How topics are told apart: each slot gets a colour, a galaxy shape and an angle.
 *
 * Colour alone isn't enough, so shape doubles it up ([[von-restorff-effect]]). Six evenly spaced
 * hues, kept clear of the Bluesky blue and Wikipedia amber, and four shapes. Live topics fill
 * the lowest free slots, so neighbouring slots never share both. Slots six apart share a colour
 * but differ in shape. Arriving dots take their topic's colour so a topic reads as one group
 * ([[law-of-similarity]]).
 */
export const TOPIC_COLORS = ['#ff6b61', '#e6dc5a', '#6fdc6a', '#3fd6d0', '#7f86ff', '#f06adb'] as const
export const SHAPE_COUNT = 4 // spiral, elliptical, barred spiral, edge-on (cells of galaxy-sprites.png)

export const topicKeywords = (c: Pick<WireCluster, 'label'>): string => c.label.join(' · ')

export function topicTitle(c: Pick<WireCluster, 'label' | 'name'>): string {
  return c.name || topicKeywords(c) || 'New topic'
}

export const topicColor = (slot: number): string => TOPIC_COLORS[slot % TOPIC_COLORS.length]
/** How much of the spin each shape shows: face-on turns fully, an ellipse barely, edge-on not at all. */
export const SHAPE_SPIN = [1, 0.15, 1, 0] as const
export const topicShape = (slot: number): number => slot % SHAPE_COUNT
/** Golden-angle steps, so neighbouring slots never sit at similar angles. */
export const topicAngle = (slot: number): number => (slot * 2.399963) % (2 * Math.PI)

/** sRGB hex to raw display values, the way every shader here wants them. */
export function rawRgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16)
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255]
}
