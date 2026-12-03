import { createContext, useContext, useEffect, useState } from 'react'
import type { Feed } from './feed'
import { MockFeed } from './mock'
import { WsFeed } from './client'
import { ReplayFeed, replayUrl } from './replay'
import type { ClustersMessage, ConnState, StatusMessage } from './types'

let feed: Feed | null = null

/** One feed per page (survives React StrictMode's double mount). `?mock=1` selects the mock. */
export function getFeed(): Feed {
  if (!feed) {
    const url = replayUrl()
    const mock = new URLSearchParams(location.search).get('mock')
    if (url) feed = new ReplayFeed(url)
    else feed = mock !== null && mock !== '0' ? new MockFeed() : new WsFeed()
  }
  return feed
}

export const FeedContext = createContext<Feed | null>(null)

export function useFeed(): Feed {
  const ctx = useContext(FeedContext)
  if (!ctx) throw new Error('FeedContext missing')
  return ctx
}

export function useConnState(): ConnState {
  const feed = useFeed()
  const [state, setState] = useState(feed.connState)
  useEffect(() => {
    setState(feed.connState)
    return feed.conn.on(setState)
  }, [feed])
  return state
}

export function useStatus(): StatusMessage | null {
  const feed = useFeed()
  const [status, setStatus] = useState(feed.lastStatus)
  useEffect(() => {
    setStatus(feed.lastStatus)
    return feed.status.on(setStatus)
  }, [feed])
  return status
}

export function useClusters(): ClustersMessage | null {
  const feed = useFeed()
  const [clusters, setClusters] = useState(feed.lastClusters)
  useEffect(() => {
    setClusters(feed.lastClusters)
    return feed.clusters.on(setClusters)
  }, [feed])
  return clusters
}

export function useFollowing(): boolean {
  const feed = useFeed()
  const timeline = feed.timeline
  const [following, setFollowing] = useState(timeline ? timeline.following() : true)
  useEffect(() => {
    if (!timeline) return undefined
    setFollowing(timeline.following())
    return timeline.changed.on(() => setFollowing(timeline.following()))
  }, [timeline])
  return following
}
