"""Τι έκανες σήμερα στον υπολογιστή: λεπτά ανά παράθυρο, μόνο για τη σημερινή μέρα."""
import json
from datetime import date
from pathlib import Path

import planner
import screen

FILE = Path(__file__).with_name("activity.json")
PRIVATE = ["inprivate", "incognito", "ανώνυμη περιήγηση"]


def load():
    today = date.today().isoformat()
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if data.get("day") != today:
        data = {"day": today, "minutes": {}}
    return data


def note():
    """Γράφει ένα λεπτό στο παράθυρο που είναι μπροστά και επιστρέφει τον τίτλο του."""
    title = screen.window_title()
    if not title or any(word in title.lower() for word in PRIVATE):
        return ""
    data = load()
    data["minutes"][title] = data["minutes"].get(title, 0) + 1
    try:
        FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return title


def summary():
    """Τα 8 παράθυρα με τον περισσότερο χρόνο."""
    top = sorted(load()["minutes"].items(), key=lambda pair: -pair[1])[:8]
    return "\n".join(f"- {title}: {planner.show_minutes(minutes)}" for title, minutes in top)