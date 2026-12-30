"""Διαβάζει το Google Calendar σου. Μόνο διαβάζει, δεν μπορεί να αλλάξει τίποτα."""
import urllib.request
from datetime import date, datetime, time, timedelta
from pathlib import Path

import icalendar
import recurring_ical_events

import planner

FILE = Path(__file__).with_name("calendar_url.txt")
IMPORTANT = ["εξετασ", "εξεταστικ", "γραφω", "παραδοσ", "προθεσμι", "exam", "deadline"]


def events(first, days=1):
    """Τα γεγονότα από μια μέρα και μετά, ως τριάδες (μέρα, ώρα, τίτλος)."""
    address = FILE.read_text(encoding="utf-8").strip()
    with urllib.request.urlopen(address, timeout=20) as reply:
        calendar = icalendar.Calendar.from_ical(reply.read())
    start = datetime.combine(first, time()).astimezone()
    end = datetime.combine(first + timedelta(days=days), time()).astimezone()
    found = []
    for event in recurring_ical_events.of(calendar).between(start, end):
        begins = event["DTSTART"].dt
        hour = "όλη μέρα"
        if isinstance(begins, datetime):
            begins = begins.astimezone()  # στην ώρα του υπολογιστή
            hour = f"{begins:%H:%M}"
            begins = begins.date()
        title = str(event.get("SUMMARY", "Χωρίς τίτλο"))
        found.append((max(begins, first), hour, title))
    return sorted(found)


def show(first, days=1):
    if not FILE.exists():
        return "Δεν έχω συνδεθεί ακόμα με το Google Calendar."
    try:
        found = events(first, days)
    except (OSError, ValueError):
        return "Δεν μπόρεσα να διαβάσω το Google Calendar."
    if not found:
        return "Το Google Calendar είναι άδειο."
    return "\n".join(f"- {planner.show_date(day.isoformat())}, {hour}: {title}"
                     for day, hour, title in found)


def evening():
    """Τι έχεις αύριο, και αν γράφεις ή παραδίδεις κάτι σε μία εβδομάδα."""
    today = date.today()
    text = "Αύριο στο Calendar:\n" + show(today + timedelta(days=1))
    try:
        for _, hour, title in events(today + timedelta(days=7)):
            if any(word in planner.plain(title) for word in IMPORTANT):
                text += f"\nΣε μία εβδομάδα έχεις «{title}» ({hour})."
    except (OSError, ValueError):
        pass
    return text
