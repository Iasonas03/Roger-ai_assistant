from datetime import date, timedelta, datetime
from pathlib import Path
import activity
import agenda
import habits
import phone
import planner
from memory import Memory
import pystray
from PIL import Image, ImageDraw
import ctypes
import threading
import time
import os
import subprocess


def make_picture():
    picture = Image.new("RGB", (64, 64), "navy")
    ImageDraw.Draw(picture).ellipse((12, 12, 52, 52), fill="orange")
    return picture


def reminder_text():
    memory = Memory(Path(__file__).resolve().parent / "memory.json")
    today = date.today()
    tomorrow = (today + timedelta(days=1)).isoformat()
    lines = []
    for task in planner.pending(memory.tasks):
        if task["due"] and task["due"] <= tomorrow:
            lines.append(planner.describe(task, memory.tasks, today))
    if not lines:
        return "Δεν έχεις κάτι επείγον."
    return "\n".join(lines)[:250]


AWAY = 30 * 60  # μισή ώρα, σε δευτερόλεπτα
CHECK = 60 * 60  # κάθε πότε ρωτάει αν συνεχίζεις


class LastInput(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def idle_seconds():
    info = LastInput()
    info.cbSize = ctypes.sizeof(info)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
    now = ctypes.windll.kernel32.GetTickCount()
    return ((now - info.dwTime) & 0xFFFFFFFF) / 1000


def current_work():
    memory = Memory(Path(__file__).resolve().parent / "memory.json")
    for task in memory.tasks:
        if memory.session and task["id"] == memory.session["task"]:
            return task["title"], datetime.fromisoformat(memory.session["start"]).timestamp()
    return None


def still_there(work, until):
    title, start = work
    spent = planner.show_minutes(max(1, round((until - start) / 60)))
    return f"Ασχολείσαι ακόμα με «{title}»; Έχεις {spent}. Αν σταμάτησες, γράψε /σταμάτα {spent}"[:250]


DISTRACTIONS = ["YouTube", "Netflix", "Instagram", "TikTok", "Facebook", "Twitch"]
drifting = 0


def look_around(icon):
    """Μία φορά το λεπτό: σημειώνει το παράθυρο και σε σκουντάει αν ξέφυγες."""
    global drifting
    title = activity.note()
    site = next((name for name in DISTRACTIONS if name.lower() in title.lower()), None)
    work = current_work()
    if title and not site:
        habits.note(title, Memory(Path(__file__).resolve().parent / "memory.json"))
    drifting = drifting + 1 if site and work else 0
    if drifting == 15:
        text = f"Ξεκίνησες «{work[0]}», αλλά είσαι 15 λεπτά στο {site}. Συνεχίζουμε;"[:250]
        icon.notify(text, "Roger")
        phone.push(text)


def watch(icon):
    last = asked = time.time() - idle_seconds()
    looked = 0
    told = date.today() if datetime.now().hour >= 20 else None
    while True:
        time.sleep(5)
        now = time.time()
        latest = now - idle_seconds()
        if latest - last > AWAY:
            work = current_work()
            text = still_there(work, last) if work else reminder_text()
            icon.notify(text, "Καλώς ήρθες πάλι, Jason!")
            asked = now
        elif now - asked > CHECK:
            work = current_work()
            asked = work[1] if work else now
            if now - asked > CHECK:
                icon.notify(still_there(work, now), "Roger")
                phone.push(still_there(work, now))
                asked = now
        last = latest
        if now - looked > 60 and now - latest < 10 * 60:
            look_around(icon)
            looked = now
        if datetime.now().hour >= 20 and told != date.today():
            told = date.today()
            phone.push(reminder_text() + "\n\n" + agenda.evening())
            if date.today().weekday() == 6:
                phone.push(habits.report(Memory(Path(__file__).resolve().parent / "memory.json")))


OLLAMA = Path.home() / "roger-ollama"


def start_ollama():
    env = os.environ.copy()
    env["OLLAMA_HOST"] = "127.0.0.1:11435"
    env["OLLAMA_MODELS"] = str(OLLAMA / "models")
    return subprocess.Popen(
        [OLLAMA / "ollama.exe", "serve"], env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW)


def stop_ollama():
    if ollama.poll() is None:
        subprocess.run(["taskkill", "/PID", str(ollama.pid), "/T", "/F"],
                       creationflags=subprocess.CREATE_NO_WINDOW)
        ollama.wait(timeout=10)


def start(icon):
    icon.visible = True
    text = reminder_text()
    print(text)
    icon.notify(text, "Roger")
    threading.Thread(target=watch, args=(icon,), 
                     daemon=True).start()
    if phone.SETTINGS.exists():
        threading.Thread(target=phone.main, daemon=True).start()


def close(icon, item):
    icon.stop()


def talk(icon, item):
    os.startfile(Path(__file__).resolve().parent /
                 "start_roger.bat")
    
    
menu = pystray.Menu(
    pystray.MenuItem("Μίλα στον Roger", talk, default=True),
    pystray.MenuItem("Κλείσιμο", close),
)
icon = pystray.Icon("roger", make_picture(), "Roger", menu)
ollama = start_ollama()
icon.run(setup=start)
stop_ollama()