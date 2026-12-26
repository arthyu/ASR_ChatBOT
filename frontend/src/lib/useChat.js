import { useCallback, useEffect, useRef, useState } from 'react'
import { getToken } from './api.js'
import { AudioQueue } from './audio.js'

const localMessage = (content) => ({
  id: `local-${crypto.randomUUID?.() ?? Math.random()}`,
  role: 'assistant',
  content,
  language: '',
})

/** Owns the chat WebSocket, the message list and reply playback for one conversation. */
export function useChat(conversationId, { onTitle }) {
  const [connected, setConnected] = useState(false)
  const [messages, setMessages] = useState([])
  const [streaming, setStreaming] = useState('')
  const [state, setState] = useState('idle') // idle | transcribing | thinking | responding
  const [speaking, setSpeaking] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const socket = useRef(null)
  const player = useRef(null)
  const streamed = useRef('')
  // True after an interruption, until the next turn begins: drops late frames.
  const discard = useRef(false)
  const titleHandler = useRef(onTitle)
  titleHandler.current = onTitle

  const resetStream = () => {
    streamed.current = ''
    setStreaming('')
  }

  const keepPartial = useCallback(() => {
    const partial = streamed.current
    if (partial.trim()) setMessages((list) => [...list, localMessage(partial)])
    resetStream()
  }, [])

  useEffect(() => {
    player.current = new AudioQueue(setSpeaking)
    let closed = false
    let retry = 0
    let timer

    const handle = (event) => {
      if (event.data instanceof Blob) {
        if (!discard.current) player.current.push(new Blob([event.data], { type: 'audio/wav' }))
        return
      }
      const data = JSON.parse(event.data)
      switch (data.type) {
        case 'ready':
          retry = 0
          setConnected(true)
          break
        case 'status':
          if (data.state !== 'responding') discard.current = false
          if (!discard.current) setState(data.state)
          break
        case 'user_message':
          discard.current = false
          setMessages((list) => [...list, data.message])
          break
        case 'token':
          if (discard.current) break
          streamed.current += data.text
          setStreaming(streamed.current)
          break
        case 'assistant_message':
          if (discard.current) break
          resetStream()
          setMessages((list) => [...list, data.message])
          break
        case 'title':
          titleHandler.current(data.conversation_id, data.title)
          break
        case 'notice':
          setNotice(data.message)
          break
        case 'error':
          setError(data.message)
          break
        case 'done':
          keepPartial()
          setState('idle')
          break
      }
    }

    const connect = () => {
      const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
      const ws = new WebSocket(`${scheme}://${location.host}/ws/chat`)
      socket.current = ws
      ws.onopen = () => ws.send(JSON.stringify({ type: 'auth', token: getToken() }))
      ws.onmessage = (event) => !closed && handle(event)
      ws.onclose = (event) => {
        if (closed) return
        setConnected(false)
        keepPartial()
        setState('idle')
        if (event.code === 4401) return window.dispatchEvent(new Event('voiceflow:logout'))
        timer = setTimeout(connect, Math.min(1000 * 2 ** retry++, 15000))
      }
    }
    // Deferred so a mount that is immediately undone never opens a socket.
    timer = setTimeout(connect, 0)

    return () => {
      closed = true
      clearTimeout(timer)
      socket.current?.close()
      player.current.clear()
    }
  }, [conversationId, keepPartial])

  const begin = (nextState) => {
    if (socket.current?.readyState !== WebSocket.OPEN) {
      setError('Not connected. Reconnecting…')
      return false
    }
    keepPartial()
    discard.current = true
    player.current.clear()
    setError('')
    setNotice('')
    setState(nextState)
    return true
  }

  const sendText = (text) => {
    if (!begin('thinking')) return false
    socket.current.send(JSON.stringify({ type: 'text', conversation_id: conversationId, text }))
    return true
  }

  const sendVoice = (blob) => {
    if (!begin('transcribing')) return
    socket.current.send(JSON.stringify({ type: 'voice', conversation_id: conversationId }))
    socket.current.send(blob)
  }

  const stop = () => {
    discard.current = true
    player.current.clear()
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send('{"type":"stop"}')
  }

  const playClip = (blob) => {
    player.current.clear()
    player.current.push(blob)
  }

  return {
    connected, messages, setMessages, streaming, state, speaking, error, setError, notice,
    sendText, sendVoice, stop, playClip,
  }
}
