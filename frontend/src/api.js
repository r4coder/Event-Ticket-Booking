export async function api(path, { token, method = 'GET', body, signal } = {}) {
  const headers = new Headers()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (body !== undefined) headers.set('Content-Type', 'application/json')

  const response = await fetch(`/api${path}`, {
    method, headers, signal, body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (response.status === 204) return null
  const payload = await response.json().catch(() => null)
  if (response.ok && payload !== null) return payload

  const detail = payload?.detail
  const message = Array.isArray(detail)
    ? detail.map(error => `${error.loc.at(-1).replaceAll('_', ' ')}: ${error.msg}`).join('. ')
    : detail || 'The server could not complete the request. Please try again.'
  const error = new Error(message)
  error.status = response.status
  throw error
}

const formatter = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', minimumFractionDigits: 0, maximumFractionDigits: 2,
})

export function money(cents) {
  return formatter.format(cents / 100)
}

export function eventDate(iso) {
  return new Intl.DateTimeFormat('en-IN', {
    weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
    hour: 'numeric', minute: '2-digit',
  }).format(new Date(iso))
}

export function localDateInput(iso) {
  if (!iso) return ''
  const date = new Date(iso)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

export function localDayBound(value, end = false) {
  if (!value) return ''
  return new Date(`${value}T${end ? '23:59:59.999' : '00:00:00'}`).toISOString()
}
