"""Η μνήμη του Roger: σημειώσεις, εργασίες και συζήτηση, σε ένα αρχείο στον υπολογιστή."""
import json
import os
from pathlib import Path


class Memory:
    def __init__(self, path):
        self.path = Path(path)
        self.notes, self.history, self.tasks = [], [], []
        self.session, self.log = None, []
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.notes, self.history = data["notes"], data["history"]
            self.tasks = data.get("tasks", [])  # η πρώτη έκδοση δεν είχε εργασίες
            self.session = data.get("session")
            self.log = data.get("log", [])

    def save(self):
        # Πρώτα προσωρινό αρχείο, ώστε να μη χαλάσει η μνήμη αν κλείσει στη μέση.
        temp = self.path.with_suffix(".tmp")
        data = {"notes": self.notes, "history": self.history, "tasks": self.tasks,
                "session": self.session, "log": self.log}
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, self.path)

    def add_exchange(self, question, answer):
        self.history += [{"role": "user", "content": question},
                         {"role": "assistant", "content": answer}]
        self.save()
