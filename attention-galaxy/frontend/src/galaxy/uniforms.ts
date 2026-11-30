import { Vector3 } from 'three'
import { CLUSTER_COUNT } from '../net/types'
import { GATE_BLUESKY, GATE_WIKIPEDIA } from './runtime'

/** Uniform holders shared by every material; the scene updates `.value` each frame. */
export const sharedUniforms = {
  uTime: { value: 0 },
  uScale: { value: 1000 }, // pixels per world unit at distance 1
  uReduced: { value: 0 },
  uClusterPos: { value: Array.from({ length: CLUSTER_COUNT }, () => new Vector3()) },
  uGateB: { value: GATE_BLUESKY },
  uGateW: { value: GATE_WIKIPEDIA },
}
