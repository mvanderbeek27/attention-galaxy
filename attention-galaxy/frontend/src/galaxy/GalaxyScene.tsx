import { useEffect } from 'react'
import { Canvas } from '@react-three/fiber'
import { useClusters, useFeed } from '../net/hooks'
import { CLUSTER_COUNT } from '../net/types'
import type { ClustersMessage } from '../net/types'
import { ClusterGlows } from './ClusterGlows'
import { Marker } from './Marker'
import { ParticleField } from './ParticleField'
import { SceneRig } from './SceneRig'
import { Stars } from './Stars'
import { GATE_BLUESKY, GATE_WIKIPEDIA, runtime } from './runtime'
import { pickSpiking } from './spike'

/** Copy a snapshot into the non-React runtime state the shaders and labels read. */
function applySnapshot(msg: ClustersMessage): void {
  runtime.clusters = msg.clusters
  for (const c of msg.clusters) {
    if (c.c < 0 || c.c >= CLUSTER_COUNT) continue
    const i = c.c * 3
    runtime.targetPos[i] = c.pos[0]
    runtime.targetPos[i + 1] = c.pos[1]
    runtime.targetPos[i + 2] = c.pos[2]
    if (!runtime.hasSnapshot) {
      runtime.curPos[i] = c.pos[0]
      runtime.curPos[i + 1] = c.pos[1]
      runtime.curPos[i + 2] = c.pos[2]
    }
  }
  runtime.hasSnapshot = true
  runtime.spiking = pickSpiking(msg.clusters, runtime.spiking)
}

function useReducedMotion(): void {
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
    const apply = () => {
      runtime.reducedMotion = mq.matches
    }
    apply()
    mq.addEventListener('change', apply)
    return () => mq.removeEventListener('change', apply)
  }, [])
}

export function GalaxyScene({
  selected,
  onSelect,
}: {
  selected: number
  onSelect: (id: number) => void
}) {
  const feed = useFeed()
  const snapshot = useClusters()
  useReducedMotion()

  // Apply snapshots straight from the feed so the scene never waits for a React render.
  useEffect(() => {
    if (feed.lastClusters) applySnapshot(feed.lastClusters)
    return feed.clusters.on(applySnapshot)
  }, [feed])

  return (
    <Canvas
      camera={{ position: [0, 70, 340], fov: 50, near: 1, far: 3000 }}
      dpr={[1, 1.5]}
      gl={{ antialias: false, powerPreference: 'high-performance' }}
      onCreated={({ gl }) => gl.setClearColor('#05060a')}
    >
      <Stars />
      <ParticleField />
      <ClusterGlows clusters={snapshot?.clusters ?? []} selected={selected} />
      <Marker mode="gateRound" color="#4aa3ff" fixed={GATE_BLUESKY} size={26} />
      <Marker mode="gateDiamond" color="#f5b041" fixed={GATE_WIKIPEDIA} size={26} />
      <Marker mode="spike" color="#ffffff" />
      <Marker mode="select" color="#cfe3ff" clusterId={selected} />
      <SceneRig onSelect={onSelect} />
    </Canvas>
  )
}
