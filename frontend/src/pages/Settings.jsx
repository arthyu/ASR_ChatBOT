import { Play, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Alert, Field, Page, Toggle } from '../components/ui.jsx'
import { api } from '../lib/api.js'
import { AudioQueue } from '../lib/audio.js'
import { useAuth } from '../lib/auth.jsx'
import { LANGUAGES } from '../lib/languages.js'

const SAMPLES = {
  en: 'Hello! This is how I sound.', es: '¡Hola! Así es como sueno.',
  fr: 'Bonjour ! Voici ma voix.', de: 'Hallo! So klinge ich.', it: 'Ciao! Questa è la mia voce.',
  pt: 'Olá! É assim que eu falo.', hi: 'नमस्ते! मेरी आवाज़ ऐसी है।',
  ml: 'നമസ്കാരം! എന്റെ ശബ്ദം ഇങ്ങനെയാണ്.', zh: '你好！这就是我的声音。',
}

export default function Settings() {
  const { user, setUser, signIn } = useAuth()
  const [voices, setVoices] = useState([])
  const [memories, setMemories] = useState([])
  const [name, setName] = useState(user.name)
  const [speed, setSpeed] = useState(user.speech_speed)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [previewing, setPreviewing] = useState(false)
  const player = useRef(null)

  useEffect(() => {
    player.current = new AudioQueue(() => {})
    Promise.all([api('/voices'), api('/memories')])
      .then(([v, m]) => { setVoices(v); setMemories(m) })
      .catch((e) => setError(e.message))
    return () => player.current.clear()
  }, [])

  const run = async (action, done = '') => {
    setError('')
    setNotice('')
    try { await action(); setNotice(done) } catch (e) { setError(e.message) }
  }
  const save = (changes) =>
    run(async () => setUser(await api('/me', { method: 'PATCH', body: changes })), 'Saved')

  const preview = async () => {
    setPreviewing(true)
    await run(async () => {
      const fallback = user.language === 'auto' ? 'en' : user.language
      const language = voices.find((v) => v.id === user.voice)?.language ?? fallback
      const blob = await api('/speech', {
        method: 'POST', raw: true, body: { text: SAMPLES[language], voice: user.voice, speed, language },
      })
      player.current.clear()
      player.current.push(blob)
    })
    setPreviewing(false)
  }

  const changePassword = (e) => {
    e.preventDefault()
    const form = e.target
    run(async () => {
      signIn(await api('/me/password', { method: 'POST', body: Object.fromEntries(new FormData(form)) }))
      form.reset()
    }, 'Password changed. Other devices have been logged out.')
  }

  const addMemory = (e) => {
    e.preventDefault()
    const form = e.target
    run(async () => {
      const memory = await api('/memories', { method: 'POST', body: { content: form.content.value } })
      setMemories((list) => [memory, ...list])
      form.reset()
    })
  }

  return (
    <Page title="Settings">
      <Alert onClose={() => setError('')}>{error}</Alert>
      <p className="sr-only" role="status">{notice}</p>
      {notice && <Alert tone="info">{notice}</Alert>}

      <section className="card space-y-4 p-5">
        <h2 className="font-semibold">Profile</h2>
        <form className="flex items-end gap-3" onSubmit={(e) => { e.preventDefault(); save({ name }) }}>
          <div className="flex-1">
            <Field label="Name">
              <input className="field" value={name} onChange={(e) => setName(e.target.value)} required maxLength={100} />
            </Field>
          </div>
          <button className="btn" disabled={!name.trim() || name === user.name}>Save</button>
        </form>
        <p className="text-sm text-soft">Signed in as {user.email}</p>
      </section>

      <section className="card space-y-5 p-5">
        <h2 className="font-semibold">Voice and language</h2>
        <Field label="Language" hint="Used to understand your speech and to choose the reply language.">
          <select className="field" value={user.language} onChange={(e) => save({ language: e.target.value })}>
            {Object.entries(LANGUAGES).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
          </select>
        </Field>
        <Field label="Voice" hint="If this voice doesn't speak the reply's language, a matching one is used.">
          <select className="field" value={user.voice} onChange={(e) => save({ voice: e.target.value })}>
            <option value="auto">Match the language</option>
            {voices.map((v) => <option key={v.id} value={v.id}>{v.label}</option>)}
          </select>
        </Field>
        <Field label={`Speech speed: ${speed.toFixed(1)}×`}>
          <input
            type="range" min="0.5" max="2" step="0.1" value={speed} className="w-full accent-accent"
            onChange={(e) => setSpeed(Number(e.target.value))}
            onPointerUp={() => save({ speech_speed: speed })}
            onKeyUp={() => save({ speech_speed: speed })}
          />
        </Field>
        <button className="btn" onClick={preview} disabled={previewing}>
          <Play size={16} /> {previewing ? 'Preparing voice…' : 'Preview voice'}
        </button>
        <Toggle
          label="Read replies aloud" checked={user.auto_speak}
          onChange={(auto_speak) => save({ auto_speak })}
        />
      </section>

      <section className="card space-y-4 p-5">
        <Toggle
          label="Long-term memory"
          hint="Remember facts you share, and use them in future conversations."
          checked={user.memory_enabled}
          onChange={(memory_enabled) => save({ memory_enabled })}
        />
        {(user.memory_enabled || memories.length > 0) && (
          <>
            <form className="flex gap-3" onSubmit={addMemory}>
              <input className="field" name="content" required maxLength={500} placeholder="Add something to remember" aria-label="New memory" />
              <button className="btn">Add</button>
            </form>
            <ul className="divide-y divide-line">
              {memories.map((m) => (
                <li key={m.id} className="flex items-center justify-between gap-3 py-2">
                  <span className="min-w-0 break-words">{m.content}</span>
                  <button
                    className="icon-btn" aria-label={`Forget: ${m.content}`}
                    onClick={() => run(async () => {
                      await api(`/memories/${m.id}`, { method: 'DELETE' })
                      setMemories((list) => list.filter((x) => x.id !== m.id))
                    })}
                  >
                    <Trash2 size={16} />
                  </button>
                </li>
              ))}
            </ul>
            {memories.length > 0 && (
              <button
                className="text-sm font-medium text-danger underline"
                onClick={() => confirm('Forget everything?') && run(async () => {
                  await api('/memories', { method: 'DELETE' })
                  setMemories([])
                })}
              >
                Forget everything
              </button>
            )}
          </>
        )}
      </section>

      <form className="card space-y-4 p-5" onSubmit={changePassword}>
        <h2 className="font-semibold">Change password</h2>
        <Field label="Current password">
          <input className="field" type="password" name="current_password" required autoComplete="current-password" />
        </Field>
        <Field label="New password" hint="At least 8 characters">
          <input className="field" type="password" name="new_password" required minLength={8} autoComplete="new-password" />
        </Field>
        <button className="btn">Change password</button>
      </form>
    </Page>
  )
}
