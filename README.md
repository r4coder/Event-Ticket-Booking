# Eventline

Eventline is a full-stack event ticket booking system built for the Incubyte TDD kata. Attendees can register, search upcoming events, reserve tickets, and cancel their own bookings before an event starts. Administrators can create, update, and remove events and add seats.

The app uses FastAPI, SQLite, JWT, React, Vite, and Tailwind CSS. Prices are displayed in INR. The API stores money as integers in paise.

## Run from the ZIP

Extract the ZIP and open a terminal inside the `event-ticket-booking` folder. Install Python 3.11 or newer. The ZIP includes the production frontend build.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.cli seed
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**macOS or Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m backend.cli seed
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [Eventline](http://localhost:8000) and select **Sign up**. The seed command inserts four demo events dated relative to the day you run it. It keeps existing records intact on repeat runs. The database and local token signing key are created under `data/`. FastAPI serves both the web app and the API. Interactive API documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs).

### Administrator access

In a second terminal, use the Python executable from your virtual environment:

```bash
python -m backend.cli create-admin --email admin@example.com --name "Eventline Admin"
```

Enter and confirm a password of at least eight characters. Sign in with that account and open **Manage events**. On Windows, you can replace `python` with `.\.venv\Scripts\python.exe` and on macOS or Linux with `.venv/bin/python`. Registration always creates an attendee account.

### Develop from Git or rebuild the frontend

Install Node.js 22.12 or newer. From the project root, start the backend as above. In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open the address printed by Vite, usually [http://localhost:5173](http://localhost:5173). Vite proxies API requests to port 8000. To produce the assets FastAPI serves, run `npm run build` in `frontend/` and then restart FastAPI.

## API

Send the session token as `Authorization: Bearer <token>` on all event and booking requests. The auth endpoints return the token and the public user profile. Tokens expire after eight hours.

| Method and route | Access | Purpose |
| --- | --- | --- |
| `POST /api/auth/register` | Public | Register with `name`, `email`, and `password` |
| `POST /api/auth/login` | Public | Sign in with `email` and `password` |
| `GET /api/events` | Signed in | List upcoming events. Admins can set `include_past=true` |
| `GET /api/events/search` | Signed in | Combine `q`, `name`, `venue`, `category`, `date_from`, `date_to`, `min_price`, and `max_price` |
| `POST /api/events` | Admin | Create an event |
| `PUT /api/events/{id}` | Admin | Update the supplied event fields |
| `DELETE /api/events/{id}` | Admin | Remove an event from inventory |
| `POST /api/events/{id}/book` | Signed in | Reserve a positive whole number of `tickets` |
| `POST /api/events/{id}/add-seats` | Admin | Add a positive whole number of `seats` |
| `GET /api/bookings/me` | Signed in | List the current user's bookings |
| `POST /api/bookings/{id}/cancel` | Booking owner | Cancel an eligible booking and restore the seats |

Event write fields are `code`, `name`, `venue`, `category`, `starts_at`, `price_cents`, and `seats_available`. For example, `price_cents: 149900` means ₹1,499. Search price bounds use rupees. Search date bounds are inclusive. API dates and ISO timestamps without offsets are interpreted as UTC. In the browser, event times and date filters use the device’s time zone.

SQLite persists users, events, and bookings. A case-insensitive unique constraint protects event codes. Each booking or cancellation acquires a SQLite write lock before inspecting seats or booking status, then commits the inventory change and booking change together. Confirmed bookings retain their original total even when an administrator changes the ticket price. Deleting an event preserves booking history and reserves the event code. The app blocks removal of upcoming events with confirmed bookings.

The app records reservations and prices. Payment collection is outside the kata scope. For local configuration, set `EVENTLINE_DB` to a different SQLite path or `EVENTLINE_SECRET` to a custom signing key of at least 32 bytes.

## Tests

With the virtual environment active:

```bash
python -m pip install -r requirements-dev.txt
python -m coverage run --source=backend -m unittest discover -s tests -v
python -m coverage report -m
```

See the [test report](docs/TEST-REPORT.md) for measured results and browser test instructions. The Git history starts with failing API tests, follows with a passing API implementation, and includes a refactor commit.

## Assessment submission

The ZIP contains `Ritheesh-Reddy-Kura.bundle` alongside the project folder. Clone the bundle to work with the Git history:

```bash
git clone Ritheesh-Reddy-Kura.bundle eventline-submission
cd eventline-submission
```

Add the original AI history using the instructions in [prompts](prompts/README.md), then regenerate the bundle before submission.

## Screenshots

### Discover and filter events

![Eventline discovery and event cards](docs/discover.jpg)

### Manage your bookings

![Confirmed booking with a cancellation action](docs/bookings.jpg)

### Admin inventory

![Administrator event inventory and controls](docs/admin.jpg)

### Mobile

![Eventline discovery on a narrow screen](docs/mobile.jpg)

Photo sources are listed in [image credits](docs/IMAGE-CREDITS.md).

## My AI Usage

Codex in ChatGPT was the AI tool used to generate this implementation. The user provided the Incubyte brief and requested a completed ZIP. Codex wrote the API tests first, implemented the database and API, built the React UI, ran the test suite and browser workflows, and prepared the README and submission bundle.

The AI-assisted workflow made it possible to turn the booking and cancellation rules into executable checks early. The concurrency cases were particularly valuable because a UI demonstration alone would not reveal whether two requests could consume the same seat or return it twice. The test report records what was actually verified with the running application. The generated work and its test results are distinct from any manual implementation or review the submitter subsequently performs.

Codex is credited in each generated commit. See [the prompt history folder](prompts/README.md) for the remaining step required by the brief before submission.
