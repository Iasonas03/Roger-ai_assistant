"""Οι εντολές του Roger. Για καινούργια, γράψε μια συνάρτηση με @skill από πάνω.

Κάθε συνάρτηση παίρνει τη μνήμη και ό,τι έγραψε ο χρήστης μετά την εντολή,
και επιστρέφει το κείμενο που θα πει ο Roger.
"""
import re
from datetime import date, datetime, timedelta
import difflib
import activity
import agenda
import habits
import planner
from planner import plain, show_date, show_minutes, sound

SKILLS = {}
HELP = []


def skill(description, *names):
    def register(function):
        for name in names:
            SKILLS[plain(name)] = function
        HELP.append(f"  /{names[0]:<12} {description}")
        return function
    return register


CAREFUL = {"σβησε", "ξεχνα", "νεα", "εγινε", "delete", "forget", "new", "done"}


def closest(word, options, cutoff=0.7):
    sounds = {sound(option): option for option in options}
    found = difflib.get_close_matches(sound(word), sounds, n=1, cutoff=cutoff)
    return sounds[found[0]] if found else None


def run(line, memory):
    name, _, text = line[1:].partition(" ")
    function = SKILLS.get(plain(name))
    if function is None:
        guess = closest(name, SKILLS)
        if guess is None:
            return "Δεν ξέρω αυτή την εντολή. Γράψε /βοήθεια."
        if guess in CAREFUL and sound(name) != sound(guess):
            return f"Μήπως εννοείς /{guess}; Γράψε το ξανά για να είμαι σίγουρος."
        function = SKILLS[guess]
    return function(memory, text.strip())

@skill("δείχνει τις εντολές", "βοήθεια", "help")
def show_help(memory, text):
    return "\n".join(["Γράψε ό,τι θέλεις, ή μία εντολή:", *HELP,
                      "  /έξοδος       κλείνει τον Roger"])


@skill("λέει ημερομηνία και ώρα", "ώρα", "time")
def show_time(memory, text):
    return datetime.now().strftime("Είναι %d/%m/%Y, ώρα %H:%M.")


@skill("κρατάει μια σημείωση, π.χ. /θυμήσου πίνω σκέτο καφέ", "θυμήσου",
       "remember")
def remember(memory, text):
    if not text:
        return "Τι να θυμάμαι; Γράψε το μετά την εντολή."
    memory.notes.append(text)
    memory.save()
    return f"Το κράτησα: {text}"


@skill("δείχνει όσα θυμάται", "σημειώσεις", "notes")
def show_notes(memory, text):
    if not memory.notes:
        return "Δεν έχω σημειώσεις ακόμη."
    return "\n".join(f"  {i}. {note}" for i, note in enumerate(memory.notes, 1))


@skill("σβήνει μια σημείωση με τον αριθμό της, π.χ. /ξέχνα 1",
       "ξέχνα", "forget")
def forget(memory, text):
    if not text.isdecimal() or not 1 <= int(text) <= len(memory.notes):
        return "Δώσε τον αριθμό μιας σημείωσης από το /σημειώσεις."
    note = memory.notes.pop(int(text) - 1)
    memory.save()
    return f"Το ξέχασα: {note}"


@skill("ξεκινάει νέα συζήτηση, κρατώντας τις σημειώσεις", "νέα", "new")
def new_chat(memory, text):
    memory.history.clear()
    memory.save()
    return "Ξεκινάμε από την αρχή."


def find_task(memory, number):
    if not number.isdecimal():
        return None
    return next((t for t in memory.tasks if t["id"] == int(number) 
                 and not t["done"]), None)


NO_TASK = "Δεν βρίσκω αυτή την εργασία. Δες τους αριθμούς με /εργασίες."


@skill("νέα εργασία, π.χ. /εργασία αναφορά | Πέμπτη | 2ω", "εργασία", "task")
def add_task(memory, text):
    title, *details = [part.strip() for part in text.split("|")]
    if not title:
        return "Γράψε π.χ. /εργασία αναφορά | Πέμπτη | 2ω"
    due, estimate = None, None
    for detail in filter(None, details):
        day, minutes = planner.parse_date(detail, date.today()), planner.parse_minutes(detail)
        if day:
            due = day.isoformat()
        elif minutes:
            estimate = minutes
        else:
            return f"Δεν κατάλαβα το «{detail}». Γράψε μέρα (αύριο, Πέμπτη, 15/1) ή χρόνο (2ω, 45λ)."
    guessed = "" if estimate else " Δεν μου είπες χρόνο, οπότε έβαλα 1 ώρα."
    task = {"id": max((t["id"] for t in memory.tasks), default=0) + 1, "title": title,
            "due": due, "estimate": estimate or 60, "spent": 0, "done": None}
    memory.tasks.append(task)
    memory.save()
    deadline = f", μέχρι {show_date(due)}" if due else ", χωρίς προθεσμία"
    return f"Το έβαλα ως {task['id']}: {title}{deadline}, {show_minutes(task['estimate'])}.{guessed}"


@skill("δείχνει τι μένει να κάνεις", "εργασίες", "tasks")
def show_tasks(memory, text):
    waiting = planner.pending(memory.tasks)
    if not waiting:
        return "Δεν έχεις εκκρεμότητες."
    return "\n".join("  " + planner.describe(t, memory.tasks, date.today()) for t in waiting)


@skill("φτιάχνει πρόγραμμα, π.χ. /πλάνο 3ω ή /πλάνο 3ω 18:00", "πλάνο", "plan")
def show_plan(memory, text):
    clock = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text)
    available = planner.parse_minutes(text.replace(clock[0], "") if clock else text)
    if not available:
        return "Πόσο χρόνο έχεις; Γράψε π.χ. /πλάνο 3ω ή /πλάνο 3ω 18:00"
    if not planner.pending(memory.tasks):
        return "Δεν έχεις εκκρεμότητες. Πρόσθεσε μία με /εργασία."
    now = datetime.now().replace(second=0, microsecond=0)
    start = now + timedelta(minutes=-now.minute % 5)
    if clock:
        start = now.replace(hour=int(clock[1]), minute=int(clock[2]))
        if start < now:
            start += timedelta(days=1)
    blocks, left_out = planner.make_plan(memory.tasks, available, start)
    lines = [f"Πλάνο για {show_date(start.date().isoformat())}:"]
    for begin, end, task, rest in blocks:
        more = f" (θα μείνουν {show_minutes(rest)})" if rest else ""
        lines.append(f"  {begin:%H:%M}-{end:%H:%M}  {task['id']}. {task['title']}{more}")
    if left_out:
        lines.append("Δεν χωράνε:")
        lines += [f"  {t['id']}. {t['title']}, {show_minutes(need)}" for t, need in left_out]
    unfinished = [t for t, _ in left_out] + [t for _, _, t, rest in blocks if rest]
    urgent = [t["title"] for t in unfinished if t["due"] and t["due"] <= start.date().isoformat()]
    if urgent:
        lines.append("Προσοχή, δεν προλαβαίνεις την προθεσμία για: " + ", ".join(urgent))
    ratio = planner.pace(memory.tasks)
    if ratio:
        lines.append(f"Υπολόγισα ότι σου παίρνουν {ratio:.1f} φορές τον χρόνο που εκτιμάς.")
    return "\n".join(lines)


@skill("γράφει χρόνο χωρίς να κλείνει την εργασία, π.χ. /δούλεψα 1 45λ", "δούλεψα", "worked")
def log_work(memory, text):
    number, _, duration = text.partition(" ")
    task, minutes = find_task(memory, number), planner.parse_minutes(duration)
    if not task:
        return NO_TASK
    if not minutes:
        return "Πόση ώρα δούλεψες; Γράψε π.χ. /δούλεψα 1 45λ"
    task["spent"] += minutes
    memory.save()
    return f"Ωραία. Στο «{task['title']}» έχεις βάλει {show_minutes(task['spent'])} συνολικά."


@skill("κλείνει εργασία με τον χρόνο που πήρε, π.χ. /έγινε 1 2ω30", "έγινε", "done")
def finish_task(memory, text):
    number, _, duration = text.partition(" ")
    task, minutes = find_task(memory, number), planner.parse_minutes(duration)
    if not task:
        return NO_TASK
    if not minutes and (duration.strip() or not task["spent"]):
        return "Πόση ώρα σου πήρε; Γράψε π.χ. /έγινε 1 2ω30"
    task["spent"] += minutes or 0
    task["done"] = date.today().isoformat()
    memory.save()
    return (f"Μπράβο! «{task['title']}»: υπολόγιζες {show_minutes(task['estimate'])}, "
            f"πήρε {show_minutes(task['spent'])}.")


@skill("σβήνει μια εργασία που δεν χρειάζεται πια, π.χ. /σβήσε 1", "σβήσε", "delete")
def delete_task(memory, text):
    task = find_task(memory, text)
    if not task:
        return NO_TASK
    memory.tasks.remove(task)
    memory.save()
    return f"Το έσβησα: {task['title']}"

@skill("λέει πόσες εργασίες μένουν", "πόσα")
def count_tasks(memory, text):
    number = len(planner.pending(memory.tasks))
    return f"Εργασίες που σου μένουν: {number}"


def guess_task(memory, line):
    said = [plain(word).strip(".,;!") for word in line.split() if len(word) > 3]
    for task in planner.pending(memory.tasks):
        for word in task["title"].split():
            if len(word) > 3 and closest(word, said):
                return task
    return None


@skill("ξεκινάει χρονόμετρο για μια εργασία, π.χ. /ξεκινάω 1", "ξεκινάω", "start")
def start_work(memory, text):
    task = find_task(memory, text)
    if not task:
        return NO_TASK
    before = ""
    if memory.session:
        open_for = datetime.now() - datetime.fromisoformat(memory.session["start"])
        if memory.session["task"] == task["id"] and open_for < timedelta(hours=12):
            return f"Το «{task['title']}» το μετράω ήδη. Καλή συνέχεια!"
        before = stop_work(memory, "") + "\n"
        if memory.session:
            return before.strip()
    now = datetime.now()
    memory.session = {"task": task["id"], "start": now.isoformat()}
    memory.save()
    return before + f"ΟΚ, το σημειώνω! Ξεκίνησες «{task['title']}» στις {now:%H:%M}. Καλή δύναμη!"


@skill("σταματάει το χρονόμετρο, ή /σταμάτα 2ω αν το ξέχασες ανοιχτό", "σταμάτα", "stop")
def stop_work(memory, text):
    if not memory.session:
        return "Δεν έχω σημειώσει ότι ξεκίνησες κάτι."
    start = datetime.fromisoformat(memory.session["start"])
    passed = max(1, round((datetime.now() - start).total_seconds() / 60))
    minutes = planner.parse_minutes(text) or passed
    task = next((t for t in memory.tasks if t["id"] == memory.session["task"]), None)
    if task and passed > 12 * 60 and not planner.parse_minutes(text):
        return (f"Το «{task['title']}» έμεινε ανοιχτό από {show_date(start.date().isoformat())}. "
            "Πόσο δούλεψες τότε; Γράψε π.χ. /σταμάτα 2ω")
    memory.session = None
    if task is None:
        memory.save()
        return "Αυτή η εργασία δεν υπάρχει πια, οπότε δεν έγραψα χρόνο."
    day = start.date().isoformat()
    task["spent"] += minutes
    memory.log.append({"day": day, "title": task["title"], "minutes": minutes})
    memory.save()
    total = sum(e["minutes"] for e in memory.log
                if e["day"] == day and e["title"] == task["title"])
    return (f"ΟΚ, μπράβο! {show_date(day)}: ασχολήθηκες {show_minutes(total)} με «{task['title']}». "
            f"Μένουν περίπου {show_minutes(planner.remaining(task, memory.tasks))}.")


@skill("δείχνει πόσο δούλεψες κάθε μέρα", "ημερολόγιο", "log")
def show_log(memory, text):
    totals = {}
    for entry in memory.log:
        key = (entry["day"], entry["title"])
        totals[key] = totals.get(key, 0) + entry["minutes"]
    if not totals:
        return "Δεν έχω μετρήσει δουλειά ακόμη. Ξεκίνα με /ξεκινάω."
    return "\n".join(f"  {show_date(day)}: {title}, {show_minutes(minutes)}"
                     for (day, title), minutes in list(totals.items())[-14:])
    
@skill("δείχνει πόση ώρα ήσουν σήμερα σε κάθε παράθυρο", "σήμερα", "today")
def show_today(memory, text):
    seen = activity.summary()
    if not seen:
        return "Δεν έχω δει τίποτα ακόμα σήμερα. Είναι ανοιχτό το εικονίδιό μου κάτω δεξιά;"
    return "Σήμερα σε είδα σε αυτά:\n" + seen

@skill("δείχνει το Google Calendar, π.χ. /ατζέντα ή /ατζέντα αύριο", "ατζέντα", "calendar")
def show_agenda(memory, text):
    for word in text.split():
        day = planner.parse_date(word.strip(";?.,!"), date.today())
        if day:
            return agenda.show(day)
    return agenda.show(date.today(), 7)

@skill("μαθαίνει σε ποια εργασία ανήκει ένα παράθυρο, π.χ. /σύνδεσε kaggle | διπλωματική", "σύνδεσε", "link")
def link_window(memory, text):
    word, _, name = [part.strip() for part in text.partition("|")]
    if len(word) < 3 or not name:
        return "Γράψε π.χ. /σύνδεσε kaggle | διπλωματική"
    task = find_task(memory, name) or guess_task(memory, name)
    if not task:
        return NO_TASK
    habits.link(word, task)
    return f"ΟΚ, όταν βλέπω «{word}» θα μετράω χρόνο στο «{task['title']}»."


@skill("δείχνει πώς δουλεύεις στα αλήθεια", "συνήθειες", "habits")
def show_habits(memory, text):
    return habits.report(memory)