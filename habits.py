"""Μαθαίνει πώς δουλεύεις στα αλήθεια: λεπτά ανά εργασία, μέρα και ώρα."""
import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path

import activity
import planner

FILE = Path(__file__).with_name("habits.json")


def load():
    if FILE.exists():
        return json.loads(FILE.read_text(encoding="utf-8"))
    return {"links": {}, "days": {}}


def save(data):
    # Πρώτα προσωρινό αρχείο, ώστε να μη χαθούν οι συνήθειες αν κλείσει στη μέση.
    temp = FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, FILE)


def link(word, task):
    """Από εδώ και πέρα, όποιο παράθυρο έχει αυτή τη λέξη ανήκει στην εργασία."""
    data = load()
    data["links"][planner.plain(word).strip()] = task["title"]
    save(data)


def which_task(title, memory, links):
    text = planner.plain(title)
    for word, name in links.items():
        if word in text:
            return name
    for task in planner.pending(memory.tasks):
        if planner.plain(task["title"]) in text:
            return task["title"]
    return None


def note(title, memory):
    """Γράφει ένα λεπτό δουλειάς. Αν είπες «ξεκινάω», μετράει η εργασία που είπες."""
    data = load()
    name = None
    if memory.session:
        name = next((t["title"] for t in memory.tasks if t["id"] == memory.session["task"]), None)
    name = name or which_task(title, memory, data["links"])
    if not name:
        return
    now = datetime.now()
    hours = data["days"].setdefault(now.date().isoformat(), {}).setdefault(name, {})
    hours[str(now.hour)] = hours.get(str(now.hour), 0) + 1
    save(data)


def totals(days, first, last):
    """Λεπτά ανά εργασία από μια μέρα μέχρι μια άλλη, μαζί με τις δύο."""
    found = {}
    for day, tasks in days.items():
        if first.isoformat() <= day <= last.isoformat():
            for name, hours in tasks.items():
                found[name] = found.get(name, 0) + sum(hours.values())
    return found


def best_hours(days):
    """Οι 3 συνεχόμενες ώρες με την περισσότερη δουλειά. None αν είναι νωρίς ακόμα."""
    if len(days) < 5:
        return None
    by_hour = [0] * 24
    for tasks in days.values():
        for hours in tasks.values():
            for hour, minutes in hours.items():
                by_hour[int(hour)] += minutes
    start = max(range(24), key=lambda h: sum(by_hour[(h + i) % 24] for i in range(3)))
    return f"{start:02}:00 με {(start + 3) % 24:02}:00"


def report(memory):
    data, today = load(), date.today()
    days = data["days"]
    week = totals(days, today - timedelta(days=6), today)
    before = totals(days, today - timedelta(days=13), today - timedelta(days=7))
    lines = []
    if week:
        lines.append("Τις τελευταίες 7 μέρες δούλεψες στα αλήθεια:")
        for name, minutes in sorted(week.items(), key=lambda pair: -pair[1]):
            lines.append(f"- {name}: {planner.show_minutes(minutes)}")
        if before:
            lines.append(f"Σύνολο {planner.show_minutes(sum(week.values()))}, "
                         f"τις προηγούμενες 7 ήταν {planner.show_minutes(sum(before.values()))}.")
    else:
        lines.append("Δεν έχω δει ακόμα δουλειά σε κάποια εργασία.")
    hours = best_hours(days)
    if hours:
        lines.append(f"Δουλεύεις περισσότερο {hours}.")
    else:
        lines.append("Για το ποιες ώρες δουλεύεις καλύτερα χρειάζομαι τουλάχιστον 5 μέρες.")
    everything = totals(days, date.min, today)
    for task in memory.tasks:
        if task["done"] and task["title"] in everything:
            lines.append(f"«{task['title']}»: υπολόγιζες {planner.show_minutes(task['estimate'])}, "
                         f"σε είδα {planner.show_minutes(everything[task['title']])}.")
    unknown = [title for title, minutes in activity.load()["minutes"].items()
               if minutes >= 10 and not which_task(title, memory, data["links"])]
    if unknown:
        lines.append("Σήμερα είδα κι αυτά, αλλά δεν ξέρω σε ποια εργασία ανήκουν:")
        lines += [f"- {title}" for title in unknown[:4]]
        lines.append("Μάθε μου με π.χ. /σύνδεσε kaggle | διπλωματική")
    return "\n".join(lines)
