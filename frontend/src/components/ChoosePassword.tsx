import { useEffect, useState } from 'react'
import { errorMessage } from '../lib/errors'

const PREFIX = '#password='

/** Il codice del link "scegli la password", se la pagina e' stata aperta da li'. */
export function passwordLinkToken(): string {
  return window.location.hash.startsWith(PREFIX) ? window.location.hash.slice(PREFIX.length) : ''
}

async function send(body: { token: string; password?: string }): Promise<{ username: string }> {
  const response = await fetch('/api/auth/password-link', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Questo link non è valido.')
  return data
}

export default function ChoosePassword({ token, onDone }: { token: string; onDone: (username: string) => void }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [repeated, setRepeated] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    send({ token }).then(data => setUsername(data.username)).catch(reason => setError(errorMessage(reason)))
  }, [token])

  const save = async (event: React.FormEvent) => {
    event.preventDefault()
    if (password !== repeated) return setError('Le due password sono diverse.')
    setSaving(true)
    setError('')
    try {
      onDone((await send({ token, password })).username)
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setSaving(false)
    }
  }

  const field = 'mt-2 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-3 text-slate-900 dark:border-slate-600 dark:bg-slate-900 dark:text-white'
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-100 p-6 dark:bg-slate-900">
      <form onSubmit={save} className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-8 shadow-xl dark:border-white/10 dark:bg-slate-800">
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">Scegli la password</h1>
        {username && <>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">Per entrare in Ermes come <strong>{username}</strong>. Almeno 8 caratteri, con maiuscola, minuscola, numero e simbolo.</p>
          <input type="hidden" autoComplete="username" value={username} readOnly />
          <label className="mt-6 block text-sm font-medium text-slate-700 dark:text-slate-200">Nuova password<input type="password" required minLength={8} autoComplete="new-password" value={password} onChange={event => setPassword(event.target.value)} className={field} /></label>
          <label className="mt-4 block text-sm font-medium text-slate-700 dark:text-slate-200">Ripeti la password<input type="password" required autoComplete="new-password" value={repeated} onChange={event => setRepeated(event.target.value)} className={field} /></label>
        </>}
        {error && <p role="alert" className="mt-4 rounded-lg bg-rose-500/10 px-3 py-2 text-sm text-rose-700 dark:text-rose-300">{error}</p>}
        {username
          ? <button disabled={saving} className="mt-6 w-full rounded-xl bg-blue-600 px-4 py-3 font-semibold text-white hover:bg-blue-500 disabled:opacity-50">{saving ? 'Salvataggio…' : 'Salva la password'}</button>
          : error && <button type="button" onClick={() => onDone('')} className="mt-6 w-full rounded-xl border border-slate-300 px-4 py-3 font-semibold text-slate-700 dark:border-slate-600 dark:text-slate-200">Vai all’accesso</button>}
      </form>
    </main>
  )
}
