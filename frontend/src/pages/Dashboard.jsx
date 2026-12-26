import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Alert, AssistantIcon, Page, Stat } from '../components/ui.jsx'
import { api } from '../lib/api.js'
import { useAuth } from '../lib/auth.jsx'

export default function Dashboard() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([api('/dashboard'), api('/assistants'), api('/conversations?limit=8')])
      .then(([stats, assistants, recent]) => setData({ stats, assistants, recent }))
      .catch((e) => setError(e.message))
  }, [])

  const start = async (assistant_id) => {
    try {
      const c = await api('/conversations', { method: 'POST', body: { assistant_id } })
      navigate(`/chat/${c.id}`)
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <Page title={`Hello, ${user.name}`}>
      <Alert onClose={() => setError('')}>{error}</Alert>
      <section>
        <h2 className="mb-3 font-semibold">Start a conversation</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {data?.assistants.map((a) => (
            <button key={a.id} onClick={() => start(a.id)} className="card p-4 text-left hover:border-accent">
              <span className="text-accent"><AssistantIcon name={a.icon} size={22} /></span>
              <span className="mt-3 block font-medium">{a.name}</span>
              <span className="mt-1 block text-sm text-soft">{a.description}</span>
            </button>
          ))}
        </div>
      </section>
      <section>
        <h2 className="mb-3 font-semibold">Your activity</h2>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat label="Conversations" value={data?.stats.conversations} />
          <Stat label="Messages sent" value={data?.stats.messages} />
          <Stat label="Sent by voice" value={data?.stats.voice_messages} />
          <Stat label="Sent in the last 7 days" value={data?.stats.messages_this_week} />
        </div>
      </section>
      <section>
        <h2 className="mb-3 font-semibold">Recent conversations</h2>
        <div className="card divide-y divide-line">
          {data?.recent.length === 0 && (
            <p className="p-4 text-soft">Nothing here yet. Pick an assistant above to begin.</p>
          )}
          {data?.recent.map((c) => (
            <Link key={c.id} to={`/chat/${c.id}`} className="flex items-center gap-3 p-4 hover:bg-tint">
              <span className="text-accent"><AssistantIcon name={c.assistant.icon} /></span>
              <span className="min-w-0 flex-1 truncate">{c.title}</span>
              <span className="shrink-0 text-sm text-soft">
                {new Date(c.updated_at).toLocaleDateString()}
              </span>
            </Link>
          ))}
        </div>
      </section>
    </Page>
  )
}
