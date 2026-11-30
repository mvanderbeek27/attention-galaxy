import { useEffect } from 'react'
import { Canvas } from '@react-three/fiber'
import { useClusters, useFeed } from '../net/hooks'
import { ClusterGlows } from './ClusterGlows'
import { FrameLimiter } from './FrameLimiter'
import { Marker } from './Marker'
import { ParticleField } from './ParticleField'
import { SceneRig } from './SceneRig'
import { Stars } from './Stars'
import { GATE_BLUESKY, GATE_WIKIPEDIA, applyClusters, runtime } from './runtime'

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
    if (feed.lastClusters) applyClusters(feed.lastClusters)
    return feed.clusters.on(applyClusters)
  }, [feed])

  return (
    <Canvas
      camera={{ position: [0, 70, 340], fov: 50, near: 1, far: 3000 }}
      dpr={[1, 1.25]}
      frameloop="never"
      gl={{ antialias: false, powerPreference: 'high-performance' }}
      onCreated={({ gl }) => gl.setClearColor('#05060a')}
    >
      <FrameLimiter />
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
