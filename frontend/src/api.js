// Thin fetch wrapper around the /v1 API.

const BASE = import.meta.env.VITE_API_BASE || ''

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })

  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const body = await res.json()
      detail = body.detail || detail
    } catch (_) {
      /* ignore */
    }
    throw new Error(detail)
  }

  return res.json()
}

export const api = {
  session: (token) =>
    request('/v1/session', { method: 'POST', body: JSON.stringify({ token }) }),

  estimate: (payload) =>
    request('/v1/estimate', { method: 'POST', body: JSON.stringify(payload) }),

  estimatePhoto: (data, files) => {
    const form = new FormData()
    form.append('data', JSON.stringify(data))
    files.forEach((f) => form.append('files', f))
    // NOTE: no Content-Type header - the browser sets the multipart boundary.
    return fetch(`${BASE}/v1/estimate/photo`, { method: 'POST', body: form }).then((r) => {
      if (!r.ok) throw new Error(`Photo estimate failed (${r.status})`)
      return r.json()
    })
  },

  complete: (payload) =>
    request('/v1/profiles/complete', { method: 'POST', body: JSON.stringify(payload) }),
}
