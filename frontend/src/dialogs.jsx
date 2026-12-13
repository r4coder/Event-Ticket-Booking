import { useEffect, useRef, useState } from 'react'
import { CalendarDays, MapPin, Ticket, X } from 'lucide-react'
import { eventDate, localDateInput, money } from './api'

export function Modal({ title, description, close, children, busy = false }) {
  const dialog = useRef(null)

  useEffect(() => {
    dialog.current.showModal()
  }, [])

  return (
    <dialog ref={dialog} aria-labelledby="dialog-title" aria-describedby={description ? 'dialog-description' : undefined}
      onCancel={event => { event.preventDefault(); if (!busy) close() }}
      onClick={event => { if (event.target === event.currentTarget && !busy) close() }}>
      <section className="dialog-inner">
        <button className="icon-button dialog-close" type="button" aria-label="Close dialog" onClick={close} disabled={busy}>
          <X size={20} />
        </button>
        <h2 id="dialog-title">{title}</h2>
        {description && <p id="dialog-description" className="muted dialog-description">{description}</p>}
        {children}
      </section>
    </dialog>
  )
}

function formValues(event) {
  return Object.fromEntries(new FormData(event.currentTarget))
}

export function ActionDialog({ dialog, close, perform, changeMode, categories }) {
  const { type, record } = dialog
  const [quantity, setQuantity] = useState('1')
  const [state, setState] = useState({ busy: false, error: '' })
  const pending = useRef(false)
  const { busy, error } = state

  function submit(action) {
    return async event => {
      event.preventDefault()
      if (pending.current) return
      const values = formValues(event)
      pending.current = true
      setState({ busy: true, error: '' })
      try {
        await perform(action(values))
        close()
      } catch (requestError) {
        setState({ busy: false, error: requestError.message })
      } finally {
        pending.current = false
      }
    }
  }

  const alert = error && <p role="alert" className="form-error">{error}</p>
  const button = (label, kind = 'button-primary') => (
    <button type="submit" className={`button ${kind} w-full`} disabled={busy}>{busy ? 'Working…' : label}</button>
  )
  const modalProps = { close, busy }

  if (type === 'login' || type === 'register') {
    const register = type === 'register'
    return (
      <Modal {...modalProps} title={register ? 'Create your account' : 'Welcome back'}
        description={register ? 'Sign up to discover events and reserve tickets.' : 'Sign in to discover events and manage your tickets.'}>
        <form className="dialog-form" onSubmit={submit(values => ({
          path: `/auth/${type}`, method: 'POST', body: values, session: true,
        }))}>
          {register && <label>Name<input name="name" autoComplete="name" required maxLength="120" /></label>}
          <label>Email<input name="email" type="email" autoComplete="email" maxLength="254" required /></label>
          <label>Password<input name="password" type="password" maxLength="128" minLength={register ? 8 : 1}
            autoComplete={register ? 'new-password' : 'current-password'} required /></label>
          {register && <small className="muted">Use at least 8 characters.</small>}
          {alert}
          {button(register ? 'Create account' : 'Sign in')}
          <p className="auth-switch muted">
            {register ? 'Already have an account?' : 'New to Eventline?'}{' '}
            <button type="button" className="text-button" disabled={busy} onClick={() => changeMode(register ? 'login' : 'register')}>
              {register ? 'Sign in' : 'Create an account'}
            </button>
          </p>
        </form>
      </Modal>
    )
  }

  if (type === 'book') {
    return (
      <Modal {...modalProps} title="Book tickets" description={record.name}>
        <ul className="event-meta list-none p-0">
          <li><CalendarDays size={16} /> {eventDate(record.starts_at)}</li>
          <li><MapPin size={16} /> {record.venue}</li>
          <li><Ticket size={16} /> {record.seats_available} seats available</li>
        </ul>
        <form className="dialog-form" onSubmit={submit(values => ({
          path: `/events/${record.id}/book`, method: 'POST', body: { tickets: Number(values.tickets) },
          message: 'Booking confirmed. Find your tickets in My bookings.',
        }))}>
          <label>Number of tickets<input name="tickets" type="number" min="1" max={record.seats_available}
            step="1" required value={quantity} onChange={event => setQuantity(event.target.value)} /></label>
          <div className="total-row"><span>Total</span><strong>{money(record.price_cents * Number(quantity))}</strong></div>
          {alert}
          {button('Confirm booking')}
        </form>
      </Modal>
    )
  }

  if (type === 'edit' || type === 'create') {
    const edit = type === 'edit'
    return (
      <Modal {...modalProps} title={edit ? 'Edit event' : 'New event'}
        description="Dates and times use your device’s time zone.">
        <form className="dialog-form" onSubmit={submit(values => ({
          path: edit ? `/events/${record.id}` : '/events',
          method: edit ? 'PUT' : 'POST',
          body: {
            code: values.code, name: values.name, venue: values.venue, category: values.category,
            starts_at: new Date(values.starts_at).toISOString(), price_cents: Math.round(Number(values.price) * 100),
            ...(edit ? {} : { seats_available: Number(values.seats_available) }),
          },
          message: edit ? 'Event updated.' : 'Event created.',
        }))}>
          <label>Event name<input name="name" defaultValue={record?.name} maxLength="120" required /></label>
          <div className="field-grid">
            <label>Event code<input name="code" defaultValue={record?.code} maxLength="32" pattern="[A-Za-z0-9_\-]+" required /></label>
            <label>Category<input name="category" list="category-options" defaultValue={record?.category || 'Concert'}
              required maxLength="120" />
              <datalist id="category-options">{categories.map(category => <option key={category} value={category} />)}</datalist>
            </label>
          </div>
          <label>Venue<input name="venue" defaultValue={record?.venue} maxLength="120" required /></label>
          <label>Start date and time<input type="datetime-local" name="starts_at" defaultValue={localDateInput(record?.starts_at)} required /></label>
          <div className="field-grid">
            <label>Ticket price (₹)<input type="number" name="price" step="0.01" min="0" max="1000000"
              defaultValue={record ? record.price_cents / 100 : ''} required /></label>
            {!edit && <label>Available seats<input type="number" name="seats_available" min="0" max="1000000000" step="1" required /></label>}
          </div>
          {alert}
          {button(edit ? 'Save changes' : 'Create event')}
        </form>
      </Modal>
    )
  }

  if (type === 'seats') {
    return (
      <Modal {...modalProps} title="Add seats" description={`${record.name} · ${record.seats_available} currently available`}>
        <form className="dialog-form" onSubmit={submit(values => ({
          path: `/events/${record.id}/add-seats`, method: 'POST', body: { seats: Number(values.seats) },
          message: 'Seats added.',
        }))}>
          <label>Seats to add<input name="seats" type="number" min="1" max="1000000000" step="1" required /></label>
          {alert}
          {button('Add seats')}
        </form>
      </Modal>
    )
  }

  const deleting = type === 'delete'
  return (
    <Modal {...modalProps} title={deleting ? 'Delete this event?' : 'Cancel this booking?'}
      description={deleting ? record.name : `${record.event_name} · ${record.tickets} ticket${record.tickets === 1 ? '' : 's'}`}>
      <form className="dialog-form" onSubmit={submit(() => deleting ? {
        path: `/events/${record.id}`, method: 'DELETE', message: 'Event deleted.',
      } : {
        path: `/bookings/${record.id}/cancel`, method: 'POST', message: 'Booking cancelled. Tickets returned to inventory.',
      })}>
        <p className="muted">{deleting ? 'This removes the event from discovery.' : 'Your tickets will be released for someone else to book.'}</p>
        {alert}
        {button(deleting ? 'Confirm deletion' : 'Confirm cancellation', 'button-danger')}
        <button className="button button-outline w-full" type="button" disabled={busy} onClick={close}>
          {deleting ? 'Keep event' : 'Keep booking'}
        </button>
      </form>
    </Modal>
  )
}
