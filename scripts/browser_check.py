"""Verify the browser against a running, seeded local app and capture screenshots."""
import argparse
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def register(page):
    page.get_by_role("button", name="Sign up", exact=True).click()
    page.get_by_label("Name", exact=True).fill("Demo Guest")
    page.get_by_label("Email").fill("browser-guest@example.com")
    page.get_by_label("Password").fill("BrowserGuest01")
    page.get_by_role("button", name="Create account", exact=True).click()
    expect(page.get_by_text("Signed in as Demo Guest")).to_be_visible()


def guest_workflow(page, screenshots):
    register(page)
    expect(page.get_by_role("heading", name="Upcoming events")).to_be_visible()
    expect(page.get_by_role("heading", name="Courtside Clash")).to_be_visible()
    if screenshots:
        page.get_by_role("button", name="Dismiss notification").click()
        page.screenshot(path=screenshots / "discover.jpg", quality=90, full_page=True)
    expect(page.get_by_role("button", name="Sold out")).to_be_disabled()
    page.get_by_role("button", name="Sports", exact=True).click()
    expect(page.get_by_role("heading", name="Design Week Summit")).to_have_count(0)
    page.get_by_role("button", name="Filters", exact=True).click()
    page.get_by_label("Max price (₹)").fill("800")
    page.get_by_role("button", name="Apply filters").click()
    expect(page.get_by_text("No events match your filters.")).to_be_visible()
    page.get_by_role("button", name="Clear filters").click()
    page.get_by_role("searchbox").fill("Courtside")
    page.get_by_role("button", name="Search", exact=True).click()
    expect(page.get_by_role("heading", name="Courtside Clash")).to_be_visible()
    expect(page.get_by_role("heading", name="Design Week Summit")).to_have_count(0)
    card = page.locator("article").filter(has=page.get_by_role("heading", name="Courtside Clash"))
    card.get_by_role("button", name="Book", exact=True).click()
    page.get_by_label("Number of tickets").fill("2")
    page.get_by_role("button", name="Confirm booking").click()
    page.get_by_role("link", name="My bookings").click()
    expect(page.get_by_text("Confirmed", exact=True)).to_be_visible()
    expect(page.get_by_text("₹1,798", exact=True)).to_be_visible()
    if screenshots:
        page.get_by_role("button", name="Dismiss notification").click()
        page.screenshot(path=screenshots / "bookings.jpg", quality=90, full_page=True)
    page.get_by_role("button", name="Cancel booking").click()
    page.get_by_role("button", name="Confirm cancellation").click()
    expect(page.get_by_text("Cancelled", exact=True)).to_be_visible()
    page.get_by_role("link", name="Discover", exact=True).click()
    expect(page.get_by_text("36 seats left", exact=True)).to_be_visible()


def admin_workflow(page, screenshots):
    page.locator("header").get_by_role("button", name="Sign in", exact=True).click()
    page.get_by_label("Email").fill("browser-admin@example.com")
    page.get_by_label("Password").fill(os.environ["EVENTLINE_ADMIN_PASSWORD"])
    page.get_by_role("dialog").get_by_role("button", name="Sign in", exact=True).click()
    page.get_by_role("link", name="Manage events").click()
    expect(page.get_by_role("heading", name="Manage events")).to_be_visible()
    expect(page.get_by_text("AFTER-HOURS", exact=True)).to_be_visible()
    if screenshots:
        page.get_by_role("button", name="Dismiss notification").click()
        page.screenshot(path=screenshots / "admin.jpg", quality=90, full_page=True)
    page.get_by_role("button", name="New event").click()
    for label, value in {
        "Event name": "Browser Test Show", "Event code": "BROWSER-SHOW",
        "Venue": "Test Hall", "Start date and time": "2099-12-25T18:00",
        "Ticket price (₹)": "10.25", "Available seats": "4",
    }.items():
        page.get_by_label(label, exact=True).fill(value)
    page.get_by_role("button", name="Create event").click()
    row = page.get_by_role("row").filter(has_text="BROWSER-SHOW")
    expect(row).to_contain_text("Browser Test Show")
    row.get_by_role("button", name="Edit").click()
    page.get_by_label("Event name").fill("Updated Browser Show")
    page.get_by_role("button", name="Save changes").click()
    expect(row).to_contain_text("Updated Browser Show")
    row.get_by_role("button", name="Add seats").click()
    page.get_by_label("Seats to add").fill("3")
    page.get_by_role("dialog").get_by_role("button", name="Add seats").click()
    expect(row.get_by_role("cell", name="7", exact=True)).to_be_visible()
    row.get_by_role("button", name="Delete").click()
    page.get_by_role("button", name="Confirm deletion").click()
    expect(row).to_have_count(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--chromium", help="Path to a system Chromium executable, if preferred.")
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        for workflow in (guest_workflow, admin_workflow):
            page = browser.new_page(viewport={"width": 1440, "height": 1050}, timezone_id="Asia/Kolkata")
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(args.url)
            workflow(page, args.screenshots)
            page.close()
            print(f"PASS {workflow.__name__}")
        mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                                  device_scale_factor=1, has_touch=True, timezone_id="Asia/Kolkata")
        mobile.on("pageerror", lambda error: errors.append(str(error)))
        mobile.goto(args.url)
        expect(mobile.get_by_role("heading", name="Good things happen live.")).to_be_visible()
        mobile.locator("header").get_by_role("button", name="Sign in", exact=True).click()
        mobile.get_by_label("Email").fill("browser-guest@example.com")
        mobile.get_by_label("Password").fill("BrowserGuest01")
        mobile.get_by_role("dialog").get_by_role("button", name="Sign in", exact=True).click()
        expect(mobile.get_by_role("heading", name="Courtside Clash")).to_be_visible()
        mobile.reload()
        expect(mobile.get_by_role("heading", name="Courtside Clash")).to_be_visible()
        assert mobile.evaluate("document.documentElement.scrollWidth === window.innerWidth"), "Mobile overflow"
        if args.screenshots:
            mobile.screenshot(path=args.screenshots / "mobile.jpg", quality=90, full_page=True)
        print("PASS mobile layout")
        assert not errors, errors
        print("PASS no uncaught browser JavaScript errors")


if __name__ == "__main__":
    main()
