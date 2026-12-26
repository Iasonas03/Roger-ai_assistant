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


SOUNDS = [
    ("ου", "u"), ("αυ", "av"), ("ευ", "ev"), ("αι", "e"), ("ει", "i"), ("οι", "i"),
    ("μπ", "b"), ("ντ", "d"), ("γκ", "g"), ("γγ", "g"),
    ("ou", "u"), ("au", "av"), ("ay", "av"), ("eu", "ev"), ("ey", "ev"),
    ("ai", "e"), ("ei", "i"), ("oi", "i"), ("mp", "b"), ("nt", "d"), ("gk", "g"),
    ("th", "8"), ("ch", "χ"), ("ph", "f"), ("h", "i"), ("3", "ξ"),
    ("ξ", "ks"), ("ψ", "ps"), ("θ", "8"), ("χ", "x"),
]
LETTERS = str.maketrans("αβγδεζηικλμνοπρστυφωbcjqwy", "avgdeziiklmnoprstifovkikoi")


def sound(text):
    """Πώς ακούγεται μια λέξη, ίδιο για ελληνικά και greeklish: εργασία, ergasia."""
    text = plain(text)
    for old, new in SOUNDS:
        text = text.replace(old, new)
    return re.sub(r"(.)\1", r"\1", text.translate(LETTERS))


def parse_minutes(text):
    """«2ω», «1,5 ώρες», «2ω30», «45λ» σε λεπτά. None αν δεν είναι διάρκεια."""
    match = re.fullmatch(
        r"(?:(\d+(?:[.,]\d+)?)\s*(?:ωρεσ|ωρα|ω|hours|hour|h|wres|wra|w))?\s*"
        r"(?:(\d+)\s*(?:λεπτα|λεπτο|λ|lepta|minutes|min|m)?)?", plain(text).strip())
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
    near = ["σήμερα", "αύριο", "μεθαύριο"]
    for days, name in enumerate(near):
        if sound(word) == sound(name):
            return today + timedelta(days=days)
    for number, name in enumerate(DAYS):
        if sound(word) == sound(name):
            return today + timedelta(days=(number - today.weekday()) % 7)
        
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
