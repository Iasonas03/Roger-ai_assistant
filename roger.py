"""Roger, προσωπικός βοηθός. Ξεκινάει με: python roger.py"""
import json
import sys
import time
from datetime import date
from pathlib import Path
import re
import activity
import planner
import screen
import skills
from brain import DONE_FORM, DONE_HELP, TASK_FORM, TASK_HELP, BrainError, OllamaBrain
from memory import Memory

HERE = Path(__file__).resolve().parent
EXIT_WORDS = {"/εξοδοσ", "/exit", "/quit"}


def build_messages(config, memory, question):
    system = config["personality"]
    if memory.notes:
        system += "\nΟ χρήστης σου ζήτησε να θυμάσαι:\n- " + "\n- ".join(memory.notes)
    today = date.today()
    system += f"\nΣήμερα είναι {planner.show_date(today.isoformat())}."
    waiting = planner.pending(memory.tasks)
    if waiting:
        system += "\nΟι εκκρεμότητες του χρήστη:\n- " + "\n- ".join(
            planner.describe(task, memory.tasks, today) for task in waiting)
    seen = activity.summary()
    if seen:
        system += "\nΧρόνος σήμερα σε κάθε παράθυρο του υπολογιστή:\n" + seen
    system += ("\nΔεν μπορείς να αλλάξεις εργασίες ή να στείλεις μηνύματα. "
               "Για νέα εργασία, πες στον χρήστη να γράψει /εργασία, και για πρόγραμμα /πλάνο.")
    limit = config["history_messages"]
    recent = memory.history[-limit:] if limit > 0 else []
    return [{"role": "system", "content": system}, *recent,
            {"role": "user", "content": question + language_hint(question)}]


def ask(config, brain, memory, question):
    problem = brain.problem()
    if problem:
        print(f"{problem} Μέχρι τότε δουλεύουν οι εντολές, δες /βοήθεια.")
        return
    print(f"{config['name']}:  δώσε μου λίγο χρόνο να σκεφτώ")
    print(f"{config['name']}: ", end="", flush=True)
    parts = []
    try:
        for part in brain.answer(build_messages(config, memory, question)):
            parts.append(part)
            print(part, end="", flush=True)
        print()
    except KeyboardInterrupt:
        print("\n(Σταμάτησα.)")
        return
    except BrainError as error:
        print(f"\n{error}")
        return
    if parts:
        memory.add_exchange(question, "".join(parts))

WISHES = ["θυμησε", "θυμισε", "υπενθυμισε", "βαλε", "προσθεσε"]


FINISHED = ["τελειωσα", "ολοκληρωσα"]
STARTING = ["ξεκιναω", "ξεκινησω", "ξεκινησα", "αρχιζω", "αρχισω"]
WISHES = ["θυμησε", "θυμισε", "υπενθυμισε", "βαλε", "προσθεσε", "remind"]
FINISHED = ["τελειωσα", "ολοκληρωσα", "finished"]
STARTING = ["ξεκιναω", "ξεκινησω", "ξεκινησα", "αρχιζω", "αρχισω", "start", "starting"]
ENGLISH = {"the", "you", "is", "are", "what", "how", "my", "and", "can", "hello", "hi", "please",
           "thanks", "have", "will", "for", "with", "it", "this", "today", "tomorrow"}


def said_yes(reply):
    return skills.closest(reply.strip(), ["ναι", "yes", "y", "ok"], 0.9) is not None


def language_hint(line):
    """Λέει στο μοντέλο σε ποια γλώσσα να απαντήσει."""
    if re.search("[α-ω]", planner.plain(line)):
        return ""
    if ENGLISH & set(re.findall("[a-z]+", line.lower())):
        return "\n(Answer in English.)"
    return "\n(Έγραψα σε greeklish. Απάντησε στα ελληνικά, με ελληνικά γράμματα.)"


def wants(line, words):
        return any(skills.closest(word, words, 0.8) for word in line.split())


def offer_task(brain, memory, line):
    if brain.problem():
        return False
    print("Μισό να το σημειώσω...")
    try:
        found = brain.fill_form(line, TASK_HELP, TASK_FORM)
        details = [found["title"].replace("|", " ").strip()]
        if planner.parse_date(found["day"], date.today()):
            details.append(found["day"])
        if planner.parse_minutes(found["duration"]):
            details.append(found["duration"])
        command = " | ".join(details)
        reply = input(f"Να βάλω εργασία «{command}»; (ναι/όχι) ")
    except KeyboardInterrupt:
        print("\n(Σταμάτησα.)")
        return True
    except BrainError as error:
        print(error)
        return False
    if not said_yes(reply):
        return False
    print(skills.add_task(memory, command))
    return True


def offer_done(brain, memory, line):
    if brain.problem():
        return False
    print("Μισό να δω ποια εννοείς...")
    names = "\n".join(f"{t['id']}. {t['title']}" for t in planner.pending(memory.tasks))
    try:
        found = brain.fill_form(line, DONE_HELP + names, DONE_FORM)
        task = skills.find_task(memory, str(found["number"]))
        if task is None:
            print("Δεν βρήκα ποια εργασία εννοείς, οπότε δεν έκλεισα καμία.")
            return False
        duration = found["duration"]
        if not planner.parse_minutes(duration):
            duration = input(f"Πόση ώρα σου πήρε το «{task['title']}»; (π.χ. 1ω30) ")
        reply = input(f"Να κλείσω το «{task['title']}» με {duration}; (ναι/όχι) ")
    except KeyboardInterrupt:
        print("\n(Σταμάτησα.)")
        return True
    except BrainError as error:
        print(error)
        return False
    if said_yes(reply):
        print(skills.finish_task(memory, f"{task['id']} {duration}"))
    else:
        print("Εντάξει, δεν έκλεισα τίποτα.")
    return True


def offer_start(memory, line):
    task = skills.guess_task(memory, line)
    if task is None or wants(line, ["αυριο", "μεθαυριο", "tomorrow"]):
        return False
    print(skills.start_work(memory, str(task["id"])))
    return True


def offer_stop(memory, line):
    if not memory.session or not wants(line, FINISHED):
        return False
    task = skills.guess_task(memory, line)
    if task and task["id"] != memory.session["task"]:
        return False
    print(skills.stop_work(memory, ""))
    return True


def offer_look(brain, line):
    if brain.problem():
        return False
    print("Πήγαινε στο παράθυρο που θέλεις να δω. Κοιτάω σε 5 δευτερόλεπτα...")
    try:
        time.sleep(5)
        title = screen.window_title()
        question = (f"Αυτή είναι η οθόνη μου. Μπροστά είναι το παράθυρο «{title}». {line}\n"
                    "Απάντησε σύντομα. Αν δεν διαβάζεις κάτι καθαρά, πες το και μη μαντεύεις.")
        message = {"role": "user", "content": question + language_hint(line),
                   "images": [screen.picture()]}
        print(f"Είδα το «{title}». Το σκέφτομαι, θα αργήσω λίγο...")
        for part in brain.answer([message]):
            print(part, end="", flush=True)
        print()
    except KeyboardInterrupt:
        print("\n(Σταμάτησα.)")
    except (BrainError, OSError) as error:
        print(f"Δεν τα κατάφερα: {error}")
    return True


def handle(config, brain, memory, line):
    if line.startswith("/"):
        print(skills.run(line, memory))
    elif line:
        if offer_stop(memory, line):
            return
        if wants(line, STARTING) and offer_start(memory, line):
            return
        if wants(line, WISHES) and offer_task(brain, memory, line):
            return
        if wants(line, FINISHED) and offer_done(brain, memory, line):
            return
        if wants(line, ["τι", "what"]) and wants(line, ["εκανα", "did"]):
            print(skills.show_today(memory, ""))
            return
        if wants(line, ["οθονη", "screen"]) and offer_look(brain, line):
            return
        ask(config, brain, memory, line)


def main():
    for stream in (sys.stdin, sys.stdout):
        # Στα Windows, όταν η είσοδος δεν είναι παράθυρο, η προεπιλογή δεν είναι UTF-8.
        stream.reconfigure(encoding="utf-8", errors="replace")
    config = json.loads((HERE / "config.json").read_text(encoding="utf-8-sig"))
    memory = Memory(HERE / "memory.json")
    brain = OllamaBrain(config)

    print(f"Γεια! Είμαι ο {config['name']}. Σε βοηθάω να οργανώνεις τις δουλειές και τον χρόνο σου.")
    print(skills.show_help(memory, ""))
    today = date.today()
    urgent = [task for task in planner.pending(memory.tasks)
              if task["due"] and task["due"] <= today.isoformat()]
    if urgent:
        print("Θέλουν προσοχή σήμερα:")
        for task in urgent:
            print("  " + planner.describe(task, memory.tasks, today))
    problem = brain.problem()
    if problem:
        print(f"{problem} Θα ξαναδοκιμάσω σε κάθε μήνυμά σου.")
    while True:
        try:
            line = input("\nΕσύ: ").strip()
        except (EOFError, KeyboardInterrupt):
            line = "/exit"
        if planner.plain(line) in EXIT_WORDS:
            print("Τα λέμε!")
            return
        memory = Memory(HERE / "memory.json")
        handle(config, brain, memory, line)


if __name__ == "__main__":
    main()
