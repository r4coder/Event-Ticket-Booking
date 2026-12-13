# Test report

Run date **13 December 2026**. The checks used Python 3.12.16, Node.js 24.24.0, and Chromium 158.0.8127.0. API tests used isolated SQLite files. Browser checks used a fresh seeded SQLite database and the production React build served by FastAPI.

| Check | Result |
| --- | --- |
| API and local setup suite | 17 passed |
| Backend statement coverage | 98% (390 of 399 statements) |
| Attendee browser flow | Passed |
| Admin browser flow | Passed |
| Mobile layout and session persistence after reload | Passed at 390 × 844 |
| Uncaught browser JavaScript exceptions | None captured in the tested flows |
| Frontend production build | Passed |

## Automated backend results

```text
test_add_seats_and_keep_booking_after_event_removal (test_api.BookingAPI.test_add_seats_and_keep_booking_after_event_removal) ... ok
test_admin_query_includes_past_and_detects_missing_events (test_api.BookingAPI.test_admin_query_includes_past_and_detects_missing_events) ... ok
test_authentication_and_roles (test_api.BookingAPI.test_authentication_and_roles) ... ok
test_cancellation_ownership_and_idempotence (test_api.BookingAPI.test_cancellation_ownership_and_idempotence) ... ok
test_concurrent_cancellation_returns_seats_once (test_api.BookingAPI.test_concurrent_cancellation_returns_seats_once) ... ok
test_concurrent_sales_do_not_oversell (test_api.BookingAPI.test_concurrent_sales_do_not_oversell) ... ok
test_date_only_filters_include_the_whole_day (test_api.BookingAPI.test_date_only_filters_include_the_whole_day) ... ok
test_event_fields_and_inventory_limits (test_api.BookingAPI.test_event_fields_and_inventory_limits) ... ok
test_past_event_cannot_be_booked_or_cancelled (test_api.BookingAPI.test_past_event_cannot_be_booked_or_cancelled) ... ok
test_price_history_and_database_persistence (test_api.BookingAPI.test_price_history_and_database_persistence) ... ok
test_ticket_validation_and_sold_out (test_api.BookingAPI.test_ticket_validation_and_sold_out) ... ok
test_unique_codes_update_and_delete (test_api.BookingAPI.test_unique_codes_update_and_delete) ... ok
test_validated_search_and_upcoming (test_api.BookingAPI.test_validated_search_and_upcoming) ... ok
test_create_admin_validates_and_rejects_duplicates (test_cli.SetupTools.test_create_admin_validates_and_rejects_duplicates) ... ok
test_foreign_key_failure_rolls_back_a_write (test_cli.SetupTools.test_foreign_key_failure_rolls_back_a_write) ... ok
test_generated_secret_persists_and_validates_a_configured_key (test_cli.SetupTools.test_generated_secret_persists_and_validates_a_configured_key) ... ok
test_seed_is_repeatable (test_cli.SetupTools.test_seed_is_repeatable) ... ok

----------------------------------------------------------------------
Ran 17 tests in 3.423s

OK
Name                  Stmts   Miss  Cover   Missing
---------------------------------------------------
backend/__init__.py       0      0   100%
backend/cli.py           46      4    91%   49-51, 63
backend/main.py         125      3    98%   58, 64, 94
backend/schemas.py       51      0   100%
backend/security.py      19      0   100%
backend/services.py     105      2    98%   62, 87
backend/storage.py       53      0   100%
---------------------------------------------------
TOTAL                   399      9    98%
```

## Browser checks

- Attendee registration, category and price filters, keyword search, disabled sold-out state, booking two tickets, total display, cancellation, and restored inventory.
- Administrator login, inventory listing, event creation and editing, adding seats, and event deletion.
- Mobile login, discovery content, session persistence after reload, and no horizontal page overflow.

To rerun these checks, build the frontend, install `requirements-dev.txt`, and install Chromium with `python -m playwright install chromium`. Use a fresh database by setting `EVENTLINE_DB` to an unused path. Set `EVENTLINE_ADMIN_PASSWORD` in both terminals to the same test password. Run the following from the project root:

```bash
python -m backend.cli seed
python -m backend.cli create-admin --email browser-admin@example.com
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Run the browser suite in the second terminal:

```bash
python scripts/browser_check.py
```

Pass `--chromium /path/to/chromium` to use an existing executable. Pass `--screenshots docs` to regenerate the screenshots. Each run registers a fixed attendee email, so use a fresh database between runs.
