import {
  ArrowUp, AudioLines, Menu, Mic, Pencil, Plus, Search, Square, Trash2, Volume2, X,
} from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import { useNavigate, useParams } from 'react-router-dom'
import remarkGfm from 'remark-gfm'
import { Alert, AssistantIcon } from '../components/ui.jsx'
import { api } from '../lib/api.js'
import { startRecording } from '../lib/audio.js'
import { useAuth } from '../lib/auth.jsx'
import { useChat } from '../lib/useChat.js'

const STATUS = { transcribing: 'Transcribing…', thinking: 'Thinking…' }

export default function Chat() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [assistants, setAssistants] = useState([])
  const [conversations, setConversations] = useState([])
  const [query, setQuery] = useState('')
  const [menu, setMenu] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api('/assistants').then(setAssistants).catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    let stale = false
    const timer = setTimeout(() => {
      api(`/conversations?q=${encodeURIComponent(query)}`)
        .then((list) => !stale && setConversations(list))
        .catch((e) => !stale && setError(e.message))
    }, query ? 250 : 0)
    return () => { stale = true; clearTimeout(timer) }
  }, [query, id])

  const setTitle = useCallback(
    (cid, title) => setConversations((list) => list.map((c) => (c.id === cid ? { ...c, title } : c))),
    [],
  )

  const run = async (action) => {
    try { await action() } catch (e) { setError(e.message) }
  }
  const create = (assistant_id) => run(async () => {
    const c = await api('/conversations', { method: 'POST', body: { assistant_id } })
    setMenu(false)
    navigate(`/chat/${c.id}`)
  })
  const rename = (c) => run(async () => {
    const title = prompt('Rename conversation', c.title)?.trim()
    if (!title) return
    await api(`/conversations/${c.id}`, { method: 'PATCH', body: { title: title.slice(0, 200) } })
    setTitle(c.id, title)
  })
  const remove = (c) => run(async () => {
    if (!confirm(`Delete "${c.title}"? This can't be undone.`)) return
    await api(`/conversations/${c.id}`, { method: 'DELETE' })
    setConversations((list) => list.filter((x) => x.id !== c.id))
    if (String(c.id) === id) navigate('/chat')
  })

  return (
    <div className="relative flex h-full">
      <aside
        className={`${menu ? 'flex' : 'hidden'} absolute inset-0 z-10 flex-col border-r border-line bg-card md:static md:flex md:w-72`}
      >
        <div className="flex gap-2 p-3">
          <button className="btn-primary flex-1" onClick={() => { setMenu(false); navigate('/chat') }}>
            <Plus size={18} /> New chat
          </button>
          <button className="icon-btn md:hidden" onClick={() => setMenu(false)} aria-label="Close history">
            <X size={18} />
          </button>
        </div>
        <div className="relative px-3 pb-2">
          <Search size={16} className="absolute left-6 top-3 text-soft" aria-hidden />
          <input
            className="field pl-9" placeholder="Search conversations" aria-label="Search conversations"
            value={query} onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <ul className="flex-1 overflow-y-auto px-2 pb-3">
          {conversations.length === 0 && (
            <li className="p-3 text-sm text-soft">{query ? 'No matches' : 'No conversations yet'}</li>
          )}
          {conversations.map((c) => (
            <li
              key={c.id}
              className={`group flex items-center rounded-lg ${String(c.id) === id ? 'bg-tint' : 'hover:bg-tint'}`}
            >
              <button
                className="flex min-w-0 flex-1 items-center gap-2 p-2 text-left"
                onClick={() => { setMenu(false); navigate(`/chat/${c.id}`) }}
              >
                <span className="text-accent"><AssistantIcon name={c.assistant.icon} size={16} /></span>
                <span className="truncate text-sm">{c.title}</span>
              </button>
              <span className="flex md:opacity-0 md:group-focus-within:opacity-100 md:group-hover:opacity-100">
                <button className="p-1.5 text-soft hover:text-ink" onClick={() => rename(c)} aria-label={`Rename ${c.title}`}>
                  <Pencil size={14} />
                </button>
                <button className="p-1.5 text-soft hover:text-danger" onClick={() => remove(c)} aria-label={`Delete ${c.title}`}>
                  <Trash2 size={14} />
                </button>
              </span>
            </li>
          ))}
        </ul>
      </aside>

      <section className="flex min-w-0 flex-1 flex-col">
        {error && <div className="p-3"><Alert onClose={() => setError('')}>{error}</Alert></div>}
        {id ? (
          <Conversation key={id} id={Number(id)} onTitle={setTitle} openMenu={() => setMenu(true)} />
        ) : (
          <div className="grid flex-1 place-items-center overflow-y-auto p-4">
            <div className="w-full max-w-xl">
              <button className="btn mb-6 md:hidden" onClick={() => setMenu(true)}><Menu size={18} /> History</button>
              <h1 className="mb-4 text-2xl font-semibold">Who would you like to talk to?</h1>
              <div className="grid gap-3 sm:grid-cols-2">
                {assistants.map((a) => (
                  <button key={a.id} onClick={() => create(a.id)} className="card p-4 text-left hover:border-accent">
                    <span className="flex items-center gap-2 font-medium">
                      <span className="text-accent"><AssistantIcon name={a.icon} /></span>{a.name}
                    </span>
                    <span className="mt-1 block text-sm text-soft">{a.description}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}

function Conversation({ id, onTitle, openMenu }) {
  const { user } = useAuth()
  const [info, setInfo] = useState(null)
  const [draft, setDraft] = useState('')
  const [recording, setRecording] = useState(false)
  const [level, setLevel] = useState(0)
  const [handsFree, setHandsFree] = useState(false)
  const recorder = useRef(null)
  const mounted = useRef(true)
  const bottom = useRef(null)
  const chat = useChat(id, { onTitle })
  const { messages, setMessages, streaming, state, speaking, setError } = chat
  const busy = state !== 'idle' || speaking

  useEffect(() => {
    mounted.current = true
    api(`/conversations/${id}`)
      .then((data) => { setInfo(data); setMessages(data.messages) })
      .catch((e) => setError(e.message))
    return () => {
      mounted.current = false
      recorder.current?.stop(false)
    }
  }, [id, setMessages, setError])

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'end' })
  }, [messages, streaming, state])

  const listen = async () => {
    if (recorder.current) return
    if (busy) chat.stop()
    recorder.current = { stop() {} } // blocks a second click while permission is pending
    try {
      const active = await startRecording({
        onLevel: (value) => mounted.current && setLevel(value),
        onDone: (blob) => {
          recorder.current = null
          if (!mounted.current) return
          setRecording(false)
          if (blob) chat.sendVoice(blob)
          else setHandsFree(false)
        },
      })
      if (!mounted.current) return active.stop(false)
      recorder.current = active
      setRecording(true)
    } catch (e) {
      recorder.current = null
      setHandsFree(false)
      setError(e.message)
    }
  }

  // Hands-free: listen again once the assistant has finished talking.
  const wasBusy = useRef(false)
  useEffect(() => {
    if (busy) { wasBusy.current = true; return }
    if (!wasBusy.current) return
    const timer = setTimeout(() => {
      wasBusy.current = false
      if (handsFree && !chat.error) listen()
    }, 400)
    return () => clearTimeout(timer)
  }, [busy, handsFree]) // eslint-disable-line react-hooks/exhaustive-deps

  const toggleHandsFree = () => {
    const next = !handsFree
    setHandsFree(next)
    if (next) { if (!busy) listen() }
    else recorder.current?.stop(false)
  }

  const send = (e) => {
    e?.preventDefault()
    const text = draft.trim()
    if (text && chat.sendText(text)) setDraft('')
  }

  const speak = async (message) => {
    if (speaking) return chat.stop()
    try {
      const language = message.language || (user.language === 'auto' ? 'en' : user.language)
      chat.playClip(await api('/speech', {
        method: 'POST', raw: true,
        body: { text: message.content.slice(0, 8000), voice: user.voice, speed: user.speech_speed, language },
      }))
    } catch (err) {
      setError(err.message)
    }
  }

  const status = recording ? 'Listening… pause to send' : speaking && state === 'idle' ? 'Speaking…' : STATUS[state]

  return (
    <>
      <div className="flex items-center gap-2 border-b border-line px-3 py-2">
        <button className="icon-btn md:hidden" onClick={openMenu} aria-label="Open history"><Menu size={18} /></button>
        {info && (
          <span className="flex items-center gap-2 text-sm font-medium">
            <span className="text-accent"><AssistantIcon name={info.assistant.icon} /></span>
            {info.assistant.name}
          </span>
        )}
        <button
          className={`ml-auto flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium ${handsFree ? 'bg-accent text-on-accent' : 'text-soft hover:bg-tint'}`}
          onClick={toggleHandsFree} aria-pressed={handsFree} disabled={!chat.connected}
          title="Keep the conversation going without clicking"
        >
          <AudioLines size={16} /> Hands-free
        </button>
      </div>

      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-3xl space-y-5 p-4">
          {info && messages.length === 0 && state === 'idle' && (
            <p className="py-16 text-center text-soft">Tap the microphone and start talking, or type a message.</p>
          )}
          {messages.map((m) => <Bubble key={m.id} message={m} onSpeak={() => speak(m)} speaking={speaking} />)}
          {streaming && <Bubble message={{ role: 'assistant', content: streaming }} />}
          <div ref={bottom} />
        </div>
      </div>

      <div className="mx-auto w-full max-w-3xl space-y-2 p-3">
        <Alert onClose={() => setError('')}>{chat.error}</Alert>
        <Alert tone="info">{chat.notice}</Alert>
        <div className="h-5 text-center text-sm text-soft" aria-live="polite">
          {status || (!chat.connected && 'Connecting…')}
        </div>
        <form onSubmit={send} className="card flex items-end gap-2 p-2 focus-within:border-accent">
          <textarea
            className="max-h-40 min-h-10 flex-1 resize-none bg-transparent px-2 py-2 outline-none placeholder:text-soft"
            style={{ fieldSizing: 'content' }}
            rows={1} value={draft} maxLength={8000} placeholder="Type a message" aria-label="Message"
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) send(e)
            }}
          />
          {busy && !recording && (
            <button type="button" className="icon-btn size-11" onClick={chat.stop} aria-label="Stop reply">
              <Square size={18} />
            </button>
          )}
          {draft.trim() ? (
            <button className="grid size-11 place-items-center rounded-full bg-accent text-on-accent" disabled={!chat.connected} aria-label="Send">
              <ArrowUp size={20} />
            </button>
          ) : (
            <button
              type="button"
              className={`grid size-11 place-items-center rounded-full ${recording ? 'bg-danger text-card' : 'bg-accent text-on-accent'}`}
              style={{ boxShadow: recording ? `0 0 0 ${Math.min(level * 120, 14)}px color-mix(in srgb, var(--c-danger) 25%, transparent)` : 'none' }}
              onClick={() => (recording ? recorder.current?.stop() : listen())}
              disabled={!chat.connected}
              aria-label={recording ? 'Finish recording' : 'Speak'}
            >
              {recording ? <Square size={18} /> : <Mic size={20} />}
            </button>
          )}
        </form>
      </div>
    </>
  )
}

function Bubble({ message, onSpeak, speaking }) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-tint px-4 py-2.5">
          {message.source === 'voice' && <Mic size={14} className="mr-1.5 inline text-accent" aria-label="Spoken" />}
          {message.content}
        </div>
      </div>
    )
  }
  return (
    <div>
      <div className="prose-chat break-words leading-relaxed">
        <Markdown remarkPlugins={[remarkGfm]}>{message.content}</Markdown>
      </div>
      {onSpeak && (
        <button className="mt-1 p-1 text-soft hover:text-ink" onClick={onSpeak} aria-label={speaking ? 'Stop audio' : 'Read aloud'}>
          {speaking ? <Square size={15} /> : <Volume2 size={16} />}
        </button>
      )}
    </div>
  )
}
