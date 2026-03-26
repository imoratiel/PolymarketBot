import { useEffect, useRef, useCallback } from 'react'

type Handler = (msg: any) => void

export function useWebSocket(onMessage: Handler) {
  const ws = useRef<WebSocket | null>(null)
  const retryTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const handlerRef = useRef(onMessage)
  handlerRef.current = onMessage

  const connect = useCallback(() => {
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const url = `${proto}://${window.location.host}/ws`
    const socket = new WebSocket(url)

    socket.onopen = () => {
      console.log('[WS] connected')
      // Keep-alive ping
      const ping = setInterval(() => {
        if (socket.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify({ type: 'ping' }))
        } else {
          clearInterval(ping)
        }
      }, 25000)
    }

    socket.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        handlerRef.current(msg)
      } catch {}
    }

    socket.onclose = () => {
      console.log('[WS] disconnected, retrying in 3s')
      retryTimer.current = setTimeout(connect, 3000)
    }

    socket.onerror = () => socket.close()

    ws.current = socket
  }, [])

  useEffect(() => {
    connect()
    return () => {
      if (retryTimer.current) clearTimeout(retryTimer.current)
      ws.current?.close()
    }
  }, [connect])
}
