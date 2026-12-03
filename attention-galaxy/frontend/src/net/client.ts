import { Feed, fetchItemsFromApi, fetchTranslationsFromApi } from './feed'
import type { ItemDetail, ServerMessage, Translation } from './types'

const MIN_DELAY_MS = 500
const MAX_DELAY_MS = 10_000

/** WebSocket client for /ws on the page's own origin; reconnects with backoff. */
export class WsFeed extends Feed {
  private ws: WebSocket | null = null
  private attempt = 0
  private timer: number | undefined
  private closed = false

  constructor() {
    super()
    this.keepHistory()
    this.connect()
  }

  fetchItems(ids: string[]): Promise<ItemDetail[]> {
    return fetchItemsFromApi(ids)
  }

  fetchTranslations(ids: string[]): Promise<Record<string, Translation>> {
    return fetchTranslationsFromApi(ids)
  }

  close(): void {
    this.closed = true
    window.clearTimeout(this.timer)
    this.closeHistory()
    this.ws?.close()
  }

  private connect(): void {
    if (this.closed) return
    this.setConn('connecting')
    const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${scheme}://${location.host}/ws`)
    this.ws = ws
    ws.onopen = () => {
      this.attempt = 0
      this.setConn('open')
    }
    ws.onmessage = (ev) => {
      if (typeof ev.data !== 'string') return
      try {
        const msg = JSON.parse(ev.data) as ServerMessage
        if (msg && typeof msg === 'object' && 'type' in msg) this.dispatch(msg)
      } catch {
        // Ignore a malformed frame; the next one will be fine.
      }
    }
    ws.onclose = () => {
      if (this.ws !== ws) return
      this.setConn('closed')
      this.scheduleReconnect()
    }
    ws.onerror = () => ws.close()
  }

  private scheduleReconnect(): void {
    if (this.closed) return
    const base = Math.min(MAX_DELAY_MS, MIN_DELAY_MS * 2 ** this.attempt)
    const delay = base * (0.75 + Math.random() * 0.5)
    this.attempt += 1
    this.timer = window.setTimeout(() => this.connect(), delay)
  }
}
