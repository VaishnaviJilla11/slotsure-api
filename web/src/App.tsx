import { useState } from 'react'
import type { FormEvent } from 'react'
import './product.css'

type Slot = {
  id: string
  title: string
  starts_at: string
  ends_at: string
  capacity: number
  available: number
}

const API = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8010'

export default function App() {
  const [slot, setSlot] = useState<Slot | null>(null)
  const [customer, setCustomer] = useState('customer-1')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [title, setTitle] = useState('Consultation')
  const [starts, setStarts] = useState('2026-12-23T10:00')
  const [ends, setEnds] = useState('2026-12-23T11:00')

  async function createSlot(event: FormEvent) {
    event.preventDefault()
    setLoading(true)
    setMessage('')
    try {
      const response = await fetch(`${API}/slots`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ owner_id: 'doctor-1', title, starts_at: starts, ends_at: ends, capacity: 1 }),
      })
      if (!response.ok) throw new Error((await response.json()).detail || 'Could not create slot')
      setSlot(await response.json())
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Could not create slot')
    } finally {
      setLoading(false)
    }
  }

  async function reserve() {
    if (!slot) return
    setLoading(true)
    setMessage('')
    try {
      const response = await fetch(`${API}/slots/${slot.id}/reservations`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': `booking-${customer}` },
        body: JSON.stringify({ customer_id: customer }),
      })
      if (!response.ok) throw new Error((await response.json()).detail || 'Booking failed')
      await response.json()
      const updated = await (await fetch(`${API}/slots/${slot.id}`)).json()
      setSlot(updated)
      setMessage('Reservation confirmed')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Booking failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="app-shell">
      <header className="topbar"><div className="wordmark"><span>SS</span> SlotSure</div><span className="availability">Live availability</span></header>
      <section className="page-grid">
        <aside className="context-panel">
          <p className="kicker">Booking operations</p>
          <h1>Secure a time. Keep it held.</h1>
          <p>SlotSure prevents overlapping schedules and protects the final seat from concurrent bookings.</p>
          <div className="signal"><b>Atomic booking</b><span>One confirmed reservation per final seat</span></div>
        </aside>
        <section className="work-panel">
          <div className="panel-heading"><div><p>Consultation desk</p><h2>Create availability</h2></div><span>1 seat / slot</span></div>
          <form onSubmit={createSlot} className="form-grid">
            <label>Appointment title<input value={title} onChange={(event) => setTitle(event.target.value)} /></label>
            <label>Starts<input type="datetime-local" value={starts} onChange={(event) => setStarts(event.target.value)} /></label>
            <label>Ends<input type="datetime-local" value={ends} onChange={(event) => setEnds(event.target.value)} /></label>
            <button className="primary" disabled={loading}>Create slot</button>
          </form>

          {slot && <article className="slot-card">
            <div><p>Selected slot</p><h3>{slot.title}</h3><span>{slot.starts_at.replace('T', ' · ').slice(0, 16)} to {slot.ends_at.slice(11, 16)}</span></div>
            <div className="seat"><b>{slot.available}</b><span>seat available</span></div>
            <label>Customer<input value={customer} onChange={(event) => setCustomer(event.target.value)} /></label>
            <button className="reserve" onClick={reserve} disabled={loading || slot.available < 1}>Reserve seat</button>
          </article>}
          {message && <div className="notice">{message}</div>}
        </section>
      </section>
    </main>
  )
}
