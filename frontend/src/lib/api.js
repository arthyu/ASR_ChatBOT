const KEY = 'voiceflow_token'

export const getToken = () => localStorage.getItem(KEY)
export const setToken = (token) =>
  token ? localStorage.setItem(KEY, token) : localStorage.removeItem(KEY)

function errorText(body, status) {
  if (typeof body?.detail === 'string') return body.detail
  if (Array.isArray(body?.detail)) {
    return body.detail
      .map((d) => `${d.loc?.at(-1) ?? ''}: ${d.msg.replace('Value error, ', '')}`.replaceAll('_', ' '))
      .join('. ')
  }
  return status >= 500 ? "The server isn't responding. Please try again." : `Request failed (${status})`
}

export async function api(path, { method = 'GET', body, raw = false } = {}) {
  const token = getToken()
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new Error("Can't reach the server. Check your connection.")
  }
  if (!response.ok) {
    if (response.status === 401 && token) window.dispatchEvent(new Event('voiceflow:logout'))
    throw new Error(errorText(await response.json().catch(() => null), response.status))
  }
  if (raw) return response.blob()
  return response.status === 204 ? null : response.json()
}
