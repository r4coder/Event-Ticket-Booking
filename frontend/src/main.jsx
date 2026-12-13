import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowDown, ArrowRight, ArrowUpRight, CalendarDays, CircleCheck, Compass, Drama, LayoutGrid,
  LogOut, MapPin, Mic2, Music2, Plus, Search, Settings2, SlidersHorizontal, Ticket, Trophy, X,
} from 'lucide-react'
import '@fontsource-variable/manrope'
import '@fontsource-variable/space-grotesk'
import { api, eventDate, localDayBound, money } from './api'
import { ActionDialog } from './dialogs'
import './styles.css'

const categories = ['Concert', 'Conference', 'Sports', 'Theatre']
const categoryIcons = new Map([['Concert', Music2], ['Conference', Mic2], ['Sports', Trophy], ['Theatre', Drama]])
const categoryImages = new Map(categories.map(category => [category, category.toLowerCase()]))
const emptyFilters = { venue: '', date_from: '', date_to: '', min_price: '', max_price: '' }
const sessionKey = 'eventline.session'

function storedSession() {
  try {
    return JSON.parse(sessionStorage.getItem(sessionKey))
  } catch {
    return null
  }
}

function activePage() {
  const page = window.location.hash.slice(1)
  return ['bookings', 'admin'].includes(page) ? page : 'discover'
}

function useCollection(path, token, revision) {
  const [result, setResult] = useState(null)
  useEffect(() => {
    if (!path || !token) return
    const controller = new AbortController()
    api(path, { token, signal: controller.signal })
      .then(items => setResult({ path, token, revision, items }))
      .catch(error => {
        if (error.name !== 'AbortError') setResult({ path, token, revision, error })
      })
    return () => controller.abort()
  }, [path, token, revision])

  return path && token && result?.path === path && result.token === token
    ? { ...result, loading: result.revision !== revision }
    : { loading: Boolean(path && token), items: [] }
}

function Brand() {
  return <a className="brand" href="#discover"><span className="brand-icon"><Ticket size={21} /></span>eventline<span className="brand-dot">.</span></a>
}

function Header({ page, user, open, logout }) {
  return (
    <header className="topbar">
      <div className="shell topbar-inner">
        <Brand />
        <nav aria-label="Main navigation">
          <a href="#discover" aria-current={page === 'discover' ? 'page' : undefined}><Compass size={17} /> Discover</a>
          <a href="#bookings" aria-current={page === 'bookings' ? 'page' : undefined}><Ticket size={17} /> My bookings</a>
          {user?.role === 'admin' && <a href="#admin" aria-current={page === 'admin' ? 'page' : undefined}><Settings2 size={17} /> Manage events</a>}
        </nav>
        <div className="header-actions">
          {user ? <>
            <span className="avatar" title={user.name} aria-label={user.name}>{user.name.slice(0, 1).toUpperCase()}</span>
            <button className="icon-button signout" type="button" title="Sign out" aria-label="Sign out" onClick={logout}><LogOut size={17} /></button>
          </> : <>
            <button className="button button-plain" type="button" onClick={() => open('login')}>Sign in</button>
            <button className="button button-primary" type="button" onClick={() => open('register')}>Sign up <ArrowUpRight size={16} /></button>
          </>}
        </div>
      </div>
    </header>
  )
}

function Hero({ signedIn, open }) {
  return (
    <section className="hero">
      <div className="hero-content">
        <p className="hero-label"><span /> THE LIVE EVENT GUIDE</p>
        <h1>Good things<br /> happen <em>live.</em></h1>
        <p className="hero-description">Find your next night out, a new idea, or a seat close to the action.</p>
        <button type="button" className="button button-lime"
          onClick={() => signedIn ? document.getElementById('events').scrollIntoView({ behavior: 'smooth' }) : open('login')}>
          {signedIn ? 'Explore events' : 'Sign in to explore'} {signedIn ? <ArrowDown size={17} /> : <ArrowRight size={17} />}
        </button>
      </div>
    </section>
  )
}

function EventMeta({ record }) {
  return (
    <ul className="event-meta">
      <li><CalendarDays size={16} /> <time dateTime={record.starts_at}>{eventDate(record.starts_at)}</time></li>
      <li><MapPin size={16} /> {record.venue}</li>
    </ul>
  )
}

function EventCard({ event, now, open }) {
  const started = Date.parse(event.starts_at) <= now
  const photo = categoryImages.get(event.category)
  const seatText = started ? 'Event started' : event.seats_available === 0 ? 'Sold out' : `${event.seats_available} seats left`
  return (
    <article className="event-card">
      <div className={`card-image ${photo || 'generic'}`}>
        {photo && <img src={`/images/${photo}.jpg`} alt="" loading="lazy" />}
        <span className="category-tag">{event.category}</span>
      </div>
      <div className="card-body">
        <h3>{event.name}</h3>
        <EventMeta record={event} />
        <div className="card-bottom">
          <div><strong className="price">{money(event.price_cents)}</strong><span className="seat-count">{seatText}</span></div>
          <button className="button button-primary" type="button" disabled={started || !event.seats_available}
            onClick={() => open('book', event)}>
            {started ? 'Started' : event.seats_available ? 'Book' : 'Sold out'}
            {!!event.seats_available && !started && <ArrowUpRight size={16} />}
          </button>
        </div>
      </div>
    </article>
  )
}

function Filters({ value, apply, close }) {
  const [draft, setDraft] = useState(value)
  const fields = [
    ['venue', 'Venue', 'text'], ['date_from', 'From date', 'date'], ['date_to', 'To date', 'date'],
    ['min_price', 'Min price (₹)', 'number'], ['max_price', 'Max price (₹)', 'number'],
  ]
  return (
    <form id="event-filters" className="filter-panel"
      onSubmit={event => { event.preventDefault(); apply(draft); close() }}>
      <div className="filter-fields">
        {fields.map(([name, label, type]) => <label key={name}>{label}
          <input type={type} value={draft[name]} placeholder={type === 'text' ? 'City or venue' : undefined}
            maxLength={type === 'text' ? 120 : undefined}
            min={type === 'number' ? 0 : name === 'date_to' ? draft.date_from || undefined : undefined}
            step={type === 'number' ? '0.01' : undefined}
            onChange={event => setDraft({ ...draft, [name]: event.target.value })} />
        </label>)}
      </div>
      <button type="submit" className="button button-primary">Apply filters</button>
    </form>
  )
}

function Empty({ icon: Icon = Ticket, title, description, children }) {
  return <div className="empty"><span className="empty-icon"><Icon size={25} /></span><h3>{title}</h3>
    {description && <p>{description}</p>}{children}</div>
}

function Discover({ session, revision, refresh, now, open }) {
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [filters, setFilters] = useState(emptyFilters)
  const [showFilters, setShowFilters] = useState(false)
  const params = new URLSearchParams(Object.entries({
    q: search, category, ...filters,
    date_from: localDayBound(filters.date_from), date_to: localDayBound(filters.date_to, true),
  }).filter(([, value]) => value !== ''))
  const token = session?.access_token
  const base = useCollection('/events', token, revision)
  const results = useCollection(params.size ? `/events/search?${params}` : null, token, revision)
  const { items, loading, error } = params.size ? results : base
  const allCategories = [...new Set([...categories, ...(base.items || []).map(event => event.category)])]
  const visibleEvents = (items || []).filter(event => Date.parse(event.starts_at) > now)
  const filterCount = Object.values(filters).filter(Boolean).length

  function clear() {
    setQuery('')
    setSearch('')
    setCategory('')
    setFilters(emptyFilters)
    setShowFilters(false)
  }

  return (
    <>
      <Hero signedIn={Boolean(session)} open={open} />
      <section id="events" className="discovery">
        <div className="section-intro">
          <div><h2>Upcoming events</h2><p>Find something worth going out for.</p></div>
          {session && !loading && !error && <span className="result-count">{visibleEvents.length} event{visibleEvents.length === 1 ? '' : 's'}</span>}
        </div>
        {session ? <>
          <div className="filter-bar">
            <form className="search-form" onSubmit={event => { event.preventDefault(); setSearch(query.trim()) }}>
              <Search size={20} />
              <input aria-label="Search events" type="search" maxLength="120" placeholder="Search event names, venues, or categories"
                value={query} onChange={event => { setQuery(event.target.value); if (!event.target.value) setSearch('') }} />
              <button className="button button-primary" type="submit">Search</button>
            </form>
            <button type="button" className="button button-outline filter-toggle" aria-expanded={showFilters}
              aria-controls="event-filters" onClick={() => setShowFilters(!showFilters)}>
              <SlidersHorizontal size={17} /> Filters{filterCount ? ` (${filterCount})` : ''}
            </button>
          </div>
          {showFilters && <Filters value={filters} apply={setFilters} close={() => setShowFilters(false)} />}
          <div className="category-list" aria-label="Event categories">
            {['', ...allCategories].map(value => {
              const Icon = value ? categoryIcons.get(value) || Ticket : LayoutGrid
              return <button type="button" className="category-button" aria-pressed={category === value} key={value}
                onClick={() => setCategory(value)}><Icon size={16} />{value || 'All events'}</button>
            })}
          </div>
          {error ? <Empty icon={Search} title="Couldn’t load events" description={error.message}>
            <button className="button button-outline" type="button" onClick={refresh}>Try again</button>
            {!!params.size && <button className="text-button" type="button" onClick={clear}>Clear filters</button>}
          </Empty> : loading && !items?.length ? <p className="loading" role="status">Loading events…</p>
            : visibleEvents.length ? <div className="event-grid">{visibleEvents.map(event => <EventCard key={event.id} event={event} now={now} open={open} />)}</div>
              : <Empty icon={Search} title={params.size ? 'No events match your filters.' : 'No upcoming events.'}>
                {!!params.size && <button className="button button-outline" type="button" onClick={clear}>Clear filters</button>}
              </Empty>}
        </> : <Empty icon={Compass} title="Sign in to discover events" description="Browse what’s coming up and book your spot.">
          <button className="button button-primary" type="button" onClick={() => open('login')}>Sign in</button>
        </Empty>}
      </section>
    </>
  )
}

function Bookings({ session, data, refresh, now, open }) {
  const { items, loading, error } = data
  return (
    <section className="inner-page">
      <div className="section-intro"><div><h1>My bookings</h1><p>View your tickets and manage your reservations.</p></div></div>
      {!session ? <Empty title="Sign in to view your bookings">
        <button className="button button-primary" type="button" onClick={() => open('login')}>Sign in</button>
      </Empty> : error ? <Empty title="Couldn’t load bookings" description={error.message}>
        <button className="button button-outline" onClick={refresh}>Try again</button>
      </Empty> : loading && !items?.length ? <p className="loading" role="status">Loading bookings…</p>
        : !items?.length ? <Empty title="You haven’t booked any tickets yet.">
          <a className="button button-primary" href="#discover">Discover events <ArrowUpRight size={16} /></a>
        </Empty> : <div className="booking-list">
          {items.map(booking => {
            const cancelled = booking.status === 'cancelled'
            const canCancel = !cancelled && !booking.event_deleted && Date.parse(booking.starts_at) > now
            return <article className="booking-card" key={booking.id}>
              <span className="booking-icon"><Ticket size={25} /></span>
              <div className="booking-main">
                <div className="booking-title"><h3>{booking.event_name}</h3><span className={`status ${booking.status}`}>{cancelled ? 'Cancelled' : 'Confirmed'}</span></div>
                <EventMeta record={booking} />
                <p className="booking-reference">Booking #{booking.id} · {booking.tickets} ticket{booking.tickets !== 1 ? 's' : ''}</p>
              </div>
              <div className="booking-actions"><strong className="price">{money(booking.total_price_cents)}</strong>
                {canCancel && <button type="button" className="button button-outline" onClick={() => open('cancel', booking)}>Cancel booking</button>}
              </div>
            </article>
          })}
        </div>}
    </section>
  )
}

function Admin({ data, refresh, now, open }) {
  const { items, loading, error } = data
  return (
    <section className="inner-page">
      <div className="section-intro">
        <div><h1>Manage events</h1><p>Create events, update details, and manage available seats.</p></div>
        <button className="button button-primary" type="button" onClick={() => open('create')}><Plus size={18} /> New event</button>
      </div>
      {error ? <Empty title="Couldn’t load inventory" description={error.message}>
        <button className="button button-outline" onClick={refresh}>Try again</button>
      </Empty> : loading && !items?.length ? <p className="loading" role="status">Loading inventory…</p>
        : !items?.length ? <Empty title="No events yet." description="Create an event to make it available for booking." />
          : <div className="table-wrap" tabIndex="0" role="region" aria-label="Event inventory">
            <table>
              <thead><tr><th scope="col">Event</th><th scope="col">Starts</th><th scope="col">Ticket price</th>
                <th scope="col">Seats available</th><th scope="col">Actions</th></tr></thead>
              <tbody>{items.map(event => <tr key={event.id}>
                <td><strong>{event.name}</strong><small>{event.code}</small></td>
                <td><time dateTime={event.starts_at}>{eventDate(event.starts_at)}</time>{Date.parse(event.starts_at) <= now && <small>Past event</small>}</td>
                <td>{money(event.price_cents)}</td><td>{event.seats_available}</td>
                <td><div className="table-actions">
                  <button className="button button-outline" type="button" onClick={() => open('edit', event)}>Edit</button>
                  <button className="button button-outline" type="button" onClick={() => open('seats', event)}>Add seats</button>
                  <button className="button button-outline delete-action" type="button" onClick={() => open('delete', event)}>Delete</button>
                </div></td>
              </tr>)}</tbody>
            </table>
          </div>}
    </section>
  )
}

function App() {
  const [page, setPage] = useState(activePage)
  const [session, setSession] = useState(storedSession)
  const [dialog, setDialog] = useState(null)
  const [message, setMessage] = useState('')
  const [revision, setRevision] = useState(0)
  const [now, setNow] = useState(Date.now)
  const token = session?.access_token
  const canManage = session?.user?.role === 'admin'
  const data = useCollection(page === 'bookings' ? '/bookings/me' : page === 'admin' && canManage ? '/events?include_past=true' : null, token, revision)

  useEffect(() => {
    const changePage = () => { setPage(activePage()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', changePage)
    const clock = window.setInterval(() => setNow(Date.now()), 1000)
    return () => { window.removeEventListener('hashchange', changePage); window.clearInterval(clock) }
  }, [])

  const open = (type, record) => setDialog({ type, record })
  const refresh = () => setRevision(value => value + 1)
  function logout() {
    sessionStorage.removeItem(sessionKey)
    setSession(null)
    setMessage('')
    window.location.hash = 'discover'
  }

  async function perform(action) {
    try {
      const result = await api(action.path, { token, method: action.method, body: action.body })
      if (action.session) {
        sessionStorage.setItem(sessionKey, JSON.stringify(result))
        setSession(result)
        setMessage(`Signed in as ${result.user.name}`)
      } else {
        setMessage(action.message)
      }
      refresh()
    } catch (error) {
      if (!action.session && error.status === 401) {
        logout()
        open('login')
        setMessage('Your session has expired. Please sign in again.')
      }
      if (error.status === 409) refresh()
      throw error
    }
  }

  return (
    <>
      <Header page={page} user={session?.user} open={open} logout={logout} />
      <main className="shell">
        {page === 'discover' && <Discover {...{ session, revision, refresh, now, open }} />}
        {page === 'bookings' && <Bookings {...{ session, data, refresh, now, open }} />}
        {page === 'admin' && (canManage ? <Admin {...{ data, refresh, now, open }} /> :
          <section className="inner-page"><Empty title="Administrator access is required.">
            <a className="button button-outline" href="#discover">Back to Discover</a>
          </Empty></section>)}
      </main>
      {message && <div className="toast" role="status">
        <CircleCheck size={20} /> <span>{message}</span>
        <button type="button" className="icon-button" aria-label="Dismiss notification" onClick={() => setMessage('')}><X size={17} /></button>
      </div>}
      <footer className="footer"><div className="shell footer-inner"><Brand /><span>Live event tickets</span></div></footer>
      {dialog && <ActionDialog key={dialog.type} dialog={dialog} close={() => setDialog(null)}
        perform={perform} changeMode={open} categories={categories} />}
    </>
  )
}

createRoot(document.getElementById('root')).render(<App />)
