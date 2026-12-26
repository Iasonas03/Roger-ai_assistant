"""Εργασίες, προθεσμίες και πλάνο. Μαθαίνει πόσο χρόνο σου παίρνουν στ' αλήθεια.

Οι υπολογισμοί γίνονται εδώ με απλή αριθμητική και όχι από το μοντέλο,
ώστε το πλάνο να βγαίνει πάντα σωστό.
"""
import re
import unicodedata
from datetime import date, datetime, timedelta
from statistics import median

DAYS = ["Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη", "Παρασκευή", "Σάββατο", "Κυριακή"]
MIN_FINISHED = 3   # πόσες τελειωμένες εργασίες θέλει πριν αρχίσει να διορθώνει
BREAK_MINUTES = 10
MIN_BLOCK = 15


def plain(text):
    """Πεζά χωρίς τόνους, ώστε το «Πέμπτη» και το «πεμπτη» να είναι το ίδιο."""
    letters = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in letters if not unicodedata.combining(c)).replace("ς", "σ")


def parse_minutes(text):
    """«2ω», «1,5 ώρες», «2ω30», «45λ» σε λεπτά. None αν δεν είναι διάρκεια."""
    match = re.fullmatch(
        r"(?:(\d+(?:[.,]\d+)?)\s*(?:ωρεσ|ωρα|ω|h))?\s*"
        r"(?:(\d+)\s*(?:λεπτα|λεπτο|λ|m)?)?", plain(text).strip())
    if not match or not any(match.groups()):
        return None
    hours, minutes = match.groups()
    if hours is None and plain(text).strip().isdigit():
        return None  # σκέτο «2»: δεν ξέρουμε αν είναι ώρες ή λεπτά
    total = round(float((hours or "0").replace(",", ".")) * 60) + int(minutes or 0)
    return total or None


def parse_date(text, today):
    """«αύριο», «Πέμπτη», «15/1» σε ημερομηνία. None αν δεν είναι ημερομηνία."""
    word = plain(text).strip()
    near = {"σημερα": 0, "αυριο": 1, "μεθαυριο": 2}
    if word in near:
        return today + timedelta(days=near[word])
    names = [plain(day) for day in DAYS]
    if word in names:
        return today + timedelta(days=(names.index(word) - today.weekday()) % 7)
    match = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", word)
    if not match:
        return None
    day, month, year = match.groups()
    try:
        result = date(int(year or today.year), int(month), int(day))
        if not year and result < today:
            result = date(today.year + 1, int(month), int(day))
        return result
    except ValueError:
        return None


def show_minutes(minutes):
    hours, rest = divmod(minutes, 60)
    return " ".join(p for p in (f"{hours}ω" if hours else "", f"{rest}λ" if rest else "") if p) or "0λ"


def show_date(iso):
    day = date.fromisoformat(iso)
    return f"{DAYS[day.weekday()]} {day:%d/%m/%Y}"


def pending(tasks):
    """Όσα μένουν, με τις πιο κοντινές προθεσμίες πρώτες."""
    return sorted((t for t in tasks if not t["done"]),
                  key=lambda t: (t["due"] or "9999", t["id"]))


def pace(tasks):
    """Πόσες φορές πάνω από την εκτίμηση παίρνουν συνήθως οι εργασίες."""
    ratios = [t["spent"] / t["estimate"] for t in tasks if t["done"]]
    return median(ratios[-20:]) if len(ratios) >= MIN_FINISHED else None


def remaining(task, tasks):
    """Ρεαλιστικός χρόνος που μένει, στρογγυλεμένος προς τα πάνω στο πεντάλεπτο."""
    expected = task["estimate"] * (pace(tasks) or 1) - task["spent"]
    return max(MIN_BLOCK, -int(-round(expected, 6) // 5) * 5)


def describe(task, tasks, today):
    text = f"{task['id']}. {task['title']}, μένουν περίπου {show_minutes(remaining(task, tasks))}"
    if task["due"]:
        late = date.fromisoformat(task["due"]) < today
        text += f", {'ΕΛΗΞΕ' if late else 'μέχρι'} {show_date(task['due'])}"
    return text


def make_plan(tasks, available, start):
    """Μοιράζει τον διαθέσιμο χρόνο. Επιστρέφει (κομμάτια, όσα δεν χώρεσαν)."""
    blocks, left_out = [], []
    now, end = start, start + timedelta(minutes=available)
    for task in pending(tasks):
        need = remaining(task, tasks)
        free = int((end - now).total_seconds() // 60)
        if free < min(need, MIN_BLOCK):
            left_out.append((task, need))
            continue
        minutes = min(need, free)
        finish = now + timedelta(minutes=minutes)
        blocks.append((now, finish, task, need - minutes))
        now = finish + timedelta(minutes=BREAK_MINUTES)
    return blocks, left_out
