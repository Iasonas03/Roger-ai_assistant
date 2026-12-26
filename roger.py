"""Roger, προσωπικός βοηθός. Ξεκινάει με: python roger.py"""
import json
import sys
from datetime import date
from pathlib import Path

import planner
import skills
from brain import BrainError, OllamaBrain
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
    system += ("\nΔεν μπορείς να αλλάξεις εργασίες ή να στείλεις μηνύματα. "
               "Για νέα εργασία, πες στον χρήστη να γράψει /εργασία, και για πρόγραμμα /πλάνο.")
    limit = config["history_messages"]
    recent = memory.history[-limit:] if limit > 0 else []
    return [{"role": "system", "content": system}, *recent,
            {"role": "user", "content": question}]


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
        if line.startswith("/"):
            print(skills.run(line, memory))
        elif line:
            ask(config, brain, memory, line)


if __name__ == "__main__":
    main()
