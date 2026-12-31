import { useEffect, useState } from 'react'
import api, { login } from './api.js'

const today = () => new Date().toLocaleDateString('en-CA') // YYYY-MM-DD, local time

// Same opening hours as the backend venue: 6:00 to 23:00.
const HOURS = Array.from({ length: 17 }, (_, i) => i + 6)

function errorText(error) {
  const detail = error.response?.data?.detail
  return typeof detail === 'string' ? detail : 'Something went wrong. Is the backend running?'
}

function Login({ onDone }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    try {
      await login(password)
      onDone()
    } catch (e) {
      setError(errorText(e))
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h1>RE:SOURCE</h1>
      <label>
        Owner password
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
      </label>
      {error && <p className="error">{error}</p>}
      <button>Log in</button>
    </form>
  )
}

function Enquiry({ item, onChange, onError }) {
  const [reply, setReply] = useState(item.reply)
  const [copied, setCopied] = useState(false)
  const [day, setDay] = useState(item.wanted_date ?? '')
  const [hour, setHour] = useState('')

  async function act(action, body) {
    try {
      await api.post(`/enquiries/${item.id}/${action}`, body)
      onChange()
    } catch (e) {
      onError(e)
    }
  }

  return (
    <article className="card">
      <div className="row">
        <span className={`badge ${item.status}`}>{item.status}</span>
        <small>{item.intent}{item.wanted_date && ` · ${item.wanted_date}`}</small>
      </div>
      <p className="message">{item.message}</p>
      {item.status === 'pending' ? (
        <>
          <textarea rows="3" value={reply} onChange={(e) => setReply(e.target.value)}
            placeholder="Write a reply" aria-label="Reply" />
          <div className="row">
            <button disabled={!reply.trim()} onClick={() => act('approve', { text: reply })}>Approve</button>
            <button className="secondary" onClick={() => act('reject')}>Reject</button>
          </div>
        </>
      ) : (
        <p>{item.reply}</p>
      )}
      {item.status === 'approved' && (
        <button className="secondary" onClick={() => navigator.clipboard.writeText(item.reply).then(() => setCopied(true))}>
          {copied ? 'Copied' : 'Copy for WhatsApp'}
        </button>
      )}
      {item.status === 'approved' && item.intent === 'booking' && (
        <div className="row">
          <input type="date" value={day} onChange={(e) => setDay(e.target.value)} aria-label="Booking date" />
          <select value={hour} onChange={(e) => setHour(e.target.value)} aria-label="Booking time">
            <option value="">Time</option>
            {HOURS.map((h) => <option key={h} value={h}>{h}:00</option>)}
          </select>
          <button disabled={!day || !hour} onClick={() => act('book', { day, hour: Number(hour) })}>
            Mark booked
          </button>
        </div>
      )}
    </article>
  )
}

function Inbox({ onLogout }) {
  const [items, setItems] = useState(null)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const [note, setNote] = useState('')

  async function upload(event) {
    const input = event.target
    const form = new FormData()
    form.append('file', input.files[0])
    setBusy(true)
    setNote('Reading the chat…')
    try {
      const { data } = await api.post('/enquiries/import', form)
      await load()
      setNote(`Added ${data.added}. Failed ${data.failed}. Not yet read: ${data.left}.`)
    } catch (e) {
      setNote('')
      fail(e)
    }
    input.value = ''
    setBusy(false)
  }

  function fail(e) {
    if (e.response?.status === 401) return onLogout()
    setError(errorText(e))
  }

  async function load() {
    try {
      const { data } = await api.get('/enquiries')
      setItems(data)
      setError('')
    } catch (e) {
      fail(e)
    }
  }

  useEffect(() => { load() }, [])

  async function add(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await api.post('/enquiries', { message, sent_on: today() })
      setMessage('')
      await load()
    } catch (e) {
      fail(e)
    }
    setBusy(false)
  }

  return (
    <>
      <header className="row">
        <h1>Inbox</h1>
        <button className="secondary" onClick={onLogout}>Log out</button>
      </header>
      <form className="card" onSubmit={add}>
        <textarea rows="2" value={message} onChange={(e) => setMessage(e.target.value)}
          placeholder="Paste a customer message" aria-label="Customer message" required />
        <button disabled={busy}>{busy ? 'Reading…' : 'Read enquiry'}</button>
      </form>
      <label className="card">
        Or upload a WhatsApp chat export (.txt)
        <input type="file" accept=".txt" disabled={busy} onChange={upload} />
        {note && <small>{note}</small>}
      </label>
      {error && <p className="error">{error}</p>}
      {items === null && !error && <p>Loading…</p>}
      {items?.length === 0 && <p>No enquiries yet. Paste a message to begin.</p>}
      {items?.map((item) => (
        <Enquiry key={item.id} item={item} onChange={load} onError={fail} />
      ))}
    </>
  )
}

export default function App() {
  const [loggedIn, setLoggedIn] = useState(Boolean(sessionStorage.getItem('token')))

  function logout() {
    sessionStorage.removeItem('token')
    setLoggedIn(false)
  }

  return <main>{loggedIn ? <Inbox onLogout={logout} /> : <Login onDone={() => setLoggedIn(true)} />}</main>
}
