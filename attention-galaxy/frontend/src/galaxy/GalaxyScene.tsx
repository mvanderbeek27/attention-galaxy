import { useEffect } from 'react'
import { Canvas } from '@react-three/fiber'
import { Color, LinearSRGBColorSpace } from 'three'
import { useClusters, useFeed } from '../net/hooks'
import { SCENERY_ON } from './scenery'
import { NearSky } from './NearSky'
import { GalacticDisk } from './GalacticDisk'
import { GasClouds } from './GasClouds'
import { AsteroidBelt } from './AsteroidBelt'
import { GateBodies } from './GateBodies'
import { Comets } from './Comets'
import { BlackHole } from './BlackHole'
import { DeepNebulae } from './DeepNebulae'
import { Collisions } from './Collisions'
import { BACKDROP_ON, Backdrop } from './Backdrop'
import { ClusterGlows } from './ClusterGlows'
import { EFFECTS_ON, Effects } from './Effects'
import { FrameLimiter } from './FrameLimiter'
import { Marker } from './Marker'
import { ParticleField } from './ParticleField'
import { SceneRig } from './SceneRig'
import { Stars } from './Stars'
import { GATE_BLUESKY, GATE_WIKIPEDIA, applyClusters, resetSnapshots, runtime } from './runtime'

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
    const offReset = feed.reset.on(resetSnapshots)
    const offClusters = feed.clusters.on(applyClusters)
    return () => {
      offReset()
      offClusters()
    }
  }, [feed])

  return (
    <Canvas
      camera={{ position: [0, 70, 340], fov: 50, near: 1, far: 3000 }}
      dpr={[1, 1.25]}
      frameloop="never"
      linear
      flat
      gl={{ antialias: false, powerPreference: 'high-performance' }}
      // `linear` means no output encoding, so give the clear colour as raw display values
      // (a plain '#05060a' would be converted to linear and come out nearly black).
      onCreated={({ gl }) => gl.setClearColor(new Color().setRGB(5 / 255, 6 / 255, 10 / 255, LinearSRGBColorSpace))}
    >
      <FrameLimiter />
      {EFFECTS_ON && <Effects />}
      {BACKDROP_ON && <Backdrop />}
      {SCENERY_ON && <NearSky />}

      {SCENERY_ON && <GalacticDisk />}

      {SCENERY_ON && <GasClouds />}

      {SCENERY_ON && <DeepNebulae />}

      {SCENERY_ON && <BlackHole />}

      {SCENERY_ON && <AsteroidBelt />}
      <Stars />
      <ParticleField />
      <ClusterGlows clusters={snapshot?.clusters ?? []} selected={selected} />
      <GateBodies />

      <Comets />

      <Collisions />
      <Marker mode="gateRound" color="#4aa3ff" fixed={GATE_BLUESKY} size={26} />
      <Marker mode="gateDiamond" color="#f5b041" fixed={GATE_WIKIPEDIA} size={26} />
      <Marker mode="spike" color="#ffffff" />
      <Marker mode="select" color="#cfe3ff" clusterId={selected} />
      <SceneRig onSelect={onSelect} />
    </Canvas>
  )
}
