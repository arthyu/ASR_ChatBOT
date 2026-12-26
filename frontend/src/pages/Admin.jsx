import { useCallback, useEffect, useState } from 'react'
import { Alert, AssistantIcon, Field, ICONS, Page, Stat, Toggle } from '../components/ui.jsx'
import { api } from '../lib/api.js'
import { useAuth } from '../lib/auth.jsx'
import { BarList, DailyChart } from '../components/charts.jsx'

const TABS = { analytics: 'Analytics', users: 'Users', assistants: 'Assistants' }

export default function Admin() {
  const [tab, setTab] = useState('analytics')
  const [error, setError] = useState('')
  const Tab = { analytics: Analytics, users: Users, assistants: Assistants }[tab]
  return (
    <Page title="Admin">
      <div className="flex gap-1 border-b border-line">
        {Object.entries(TABS).map(([key, label]) => (
          <button
            key={key} aria-pressed={tab === key} onClick={() => { setTab(key); setError('') }}
            className={`-mb-px border-b-2 px-4 py-2 font-medium ${tab === key ? 'border-accent text-accent' : 'border-transparent text-soft'}`}
          >
            {label}
          </button>
        ))}
      </div>
      <Alert onClose={() => setError('')}>{error}</Alert>
      <Tab onError={setError} />
    </Page>
  )
}

function Analytics({ onError }) {
  const [days, setDays] = useState(14)
  const [data, setData] = useState(null)
  useEffect(() => {
    api(`/admin/analytics?days=${days}`).then(setData).catch((e) => onError(e.message))
  }, [days, onError])
  if (!data) return <p className="text-soft">Loading…</p>
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Users" value={data.users} />
        <Stat label="Active in the last 7 days" value={data.active_users_7d} />
        <Stat label="Conversations" value={data.conversations} />
        <Stat label="Messages sent" value={data.messages} />
      </div>
      <label className="flex items-center gap-2 text-sm">
        Show
        <select className="field w-auto" value={days} onChange={(e) => setDays(Number(e.target.value))}>
          {[7, 14, 30, 90].map((n) => <option key={n} value={n}>last {n} days</option>)}
        </select>
      </label>
      <section className="card p-5">
        <h2 className="font-semibold">Messages per day</h2>
        <DailyChart data={data.daily} />
        <p className="mt-3 text-sm text-soft">
          Average time to first word:{' '}
          {data.avg_response_ms == null ? 'no data yet' : `${(data.avg_response_ms / 1000).toFixed(1)} s`}
        </p>
      </section>
      <section className="card p-5">
        <h2 className="mb-4 font-semibold">Messages by assistant, all time</h2>
        <BarList data={data.by_assistant} />
      </section>
    </div>
  )
}

function Users({ onError }) {
  const { user: me } = useAuth()
  const [query, setQuery] = useState('')
  const [users, setUsers] = useState(null)

  const load = useCallback(
    () => api(`/admin/users?q=${encodeURIComponent(query)}`).then(setUsers).catch((e) => onError(e.message)),
    [query, onError],
  )
  useEffect(() => {
    const timer = setTimeout(load, query ? 250 : 0)
    return () => clearTimeout(timer)
  }, [load, query])

  const act = (path, options) => api(path, options).then(load).catch((e) => onError(e.message))
  const patch = (u, body) => act(`/admin/users/${u.id}`, { method: 'PATCH', body })

  return (
    <div className="space-y-4">
      <input className="field max-w-sm" placeholder="Search by name or email" aria-label="Search users"
        value={query} onChange={(e) => setQuery(e.target.value)} />
      <div className="card overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-line text-soft">
            <tr>{['User', 'Joined', 'Chats', 'Messages', 'Status', ''].map((h) => <th key={h} className="p-3 font-medium">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-line">
            {users?.map((u) => (
              <tr key={u.id}>
                <td className="p-3"><div className="font-medium">{u.name}</div><div className="text-soft">{u.email}</div></td>
                <td className="p-3">{new Date(u.created_at).toLocaleDateString()}</td>
                <td className="p-3">{u.conversations}</td>
                <td className="p-3">{u.messages}</td>
                <td className="p-3">{u.is_active ? 'Active' : 'Disabled'}{u.is_admin && ', admin'}</td>
                <td className="whitespace-nowrap p-3 text-right">
                  {u.id === me.id ? <span className="text-soft">You</span> : (
                    <span className="space-x-3">
                      <button className="text-accent underline" onClick={() => patch(u, { is_active: !u.is_active })}>
                        {u.is_active ? 'Disable' : 'Enable'}
                      </button>
                      <button className="text-accent underline" onClick={() => patch(u, { is_admin: !u.is_admin })}>
                        {u.is_admin ? 'Remove admin' : 'Make admin'}
                      </button>
                      <button
                        className="text-danger underline"
                        onClick={() => confirm(`Delete ${u.email} and all their conversations?`) &&
                          act(`/admin/users/${u.id}`, { method: 'DELETE' })}
                      >
                        Delete
                      </button>
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {users?.length === 0 && <p className="p-4 text-soft">No users found</p>}
      </div>
    </div>
  )
}

const BLANK = { name: '', description: '', icon: 'sparkles', system_prompt: '', model: '', temperature: 0.7, is_active: true }

function Assistants({ onError }) {
  const [list, setList] = useState([])
  const [models, setModels] = useState(null)
  const [editing, setEditing] = useState(null)

  const load = useCallback(() => api('/admin/assistants').then(setList).catch((e) => onError(e.message)), [onError])
  useEffect(() => {
    load()
    api('/admin/models').then(setModels).catch((e) => onError(e.message))
  }, [load, onError])

  const set = (key) => (e) => setEditing({ ...editing, [key]: e.target.value })
  const save = async (e) => {
    e.preventDefault()
    const { id, ...body } = editing
    try {
      await api(`/admin/assistants${id ? `/${id}` : ''}`, {
        method: id ? 'PUT' : 'POST', body: { ...body, temperature: Number(body.temperature) },
      })
      setEditing(null)
      onError('')
      load()
    } catch (err) { onError(err.message) }
  }
  const remove = async () => {
    if (!confirm(`Delete ${editing.name}?`)) return
    try {
      await api(`/admin/assistants/${editing.id}`, { method: 'DELETE' })
      setEditing(null)
      load()
    } catch (err) { onError(err.message) }
  }

  if (editing) {
    const options = [...new Set([...(models?.models ?? []), editing.model].filter(Boolean))]
    return (
      <form className="card space-y-4 p-5" onSubmit={save}>
        <h2 className="font-semibold">{editing.id ? 'Edit assistant' : 'New assistant'}</h2>
        <Field label="Name"><input className="field" required maxLength={100} value={editing.name} onChange={set('name')} /></Field>
        <Field label="Description"><input className="field" maxLength={300} value={editing.description} onChange={set('description')} /></Field>
        <Field label="Instructions" hint="Sets the assistant's personality and behaviour.">
          <textarea className="field" rows={6} required maxLength={8000} value={editing.system_prompt} onChange={set('system_prompt')} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Icon">
            <select className="field" value={editing.icon} onChange={set('icon')}>
              {Object.keys(ICONS).map((i) => <option key={i} value={i}>{i.replace('-', ' ')}</option>)}
            </select>
          </Field>
          <Field label="Model" hint={models?.error}>
            <select className="field" value={editing.model} onChange={set('model')}>
              <option value="">Default ({models?.default ?? '…'})</option>
              {options.map((m) => <option key={m}>{m}</option>)}
            </select>
          </Field>
          <Field label="Creativity (0–2)">
            <input className="field" type="number" min="0" max="2" step="0.1" required value={editing.temperature} onChange={set('temperature')} />
          </Field>
        </div>
        <Toggle label="Available to users" checked={editing.is_active} onChange={(is_active) => setEditing({ ...editing, is_active })} />
        <div className="flex gap-3">
          <button className="btn-primary">Save</button>
          <button type="button" className="btn" onClick={() => setEditing(null)}>Cancel</button>
          {editing.id && <button type="button" className="ml-auto text-danger underline" onClick={remove}>Delete</button>}
        </div>
      </form>
    )
  }
  return (
    <div className="space-y-4">
      <button className="btn-primary" onClick={() => setEditing(BLANK)}>New assistant</button>
      <div className="card divide-y divide-line">
        {list.map((a) => (
          <button key={a.id} onClick={() => setEditing(a)} className="flex w-full items-center gap-3 p-4 text-left hover:bg-tint">
            <span className="text-accent"><AssistantIcon name={a.icon} /></span>
            <span className="flex-1">
              <span className="block font-medium">{a.name}</span>
              <span className="block text-sm text-soft">{a.description}</span>
            </span>
            <span className="text-sm text-soft">{a.is_active ? a.model || 'Default model' : 'Disabled'}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
