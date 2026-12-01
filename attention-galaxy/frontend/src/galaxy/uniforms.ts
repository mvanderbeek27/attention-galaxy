import { Vector2, Vector3 } from 'three'
import { K_MAX } from '../net/types'
import { GATE_BLUESKY, GATE_WIKIPEDIA } from './runtime'
import { TOPIC_COLORS, rawRgb } from './topicStyle'

/** Uniform holders shared by every material; the scene updates `.value` each frame. */
export const sharedUniforms = {
  uTime: { value: 0 },
  uScale: { value: 1000 }, // pixels per world unit at distance 1
  uReduced: { value: 0 },
  uClusterPos: { value: Array.from({ length: K_MAX }, () => new Vector3()) },
  // Per slot: x = alpha, y = "since" (dots spawned earlier belong to an older topic).
  uSlot: { value: Array.from({ length: K_MAX }, () => new Vector2(0, -1)) },
  uGateB: { value: GATE_BLUESKY },
  uGateW: { value: GATE_WIKIPEDIA },
  uTopicColor: { value: TOPIC_COLORS.map((h) => new Vector3(...rawRgb(h))) },
}
