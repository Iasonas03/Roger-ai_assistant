"""Ο Roger στο κινητό, μέσω Telegram. Ξεκινάει με: py -3 phone.py"""
import json
import secrets
import time
import urllib.error
import urllib.request

import roger
from brain import OllamaBrain
from memory import Memory

SETTINGS = roger.HERE / "telegram.json"


class TooLate(Exception):
    """Απάντησες πολύ μετά την ερώτηση, άρα μάλλον λες κάτι καινούριο."""


class Phone:
    def __init__(self, token, chat=None):
        self.token, self.chat = token, chat
        self.next_update = 0
        self.unfinished = ""
        self.waiting = None

    def call(self, method, **data):
        body = json.dumps(data).encode("utf-8")
        request = urllib.request.Request(
            f"https://api.telegram.org/bot{self.token}/{method}", body,
            {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.load(reply)["result"]

    def messages(self):
        """Δίνει ένα ένα τα μηνύματα που έρχονται, για πάντα."""
        while True:
            try:
                updates = self.call("getUpdates", offset=self.next_update, timeout=30)
            except (OSError, ValueError):
                time.sleep(5)  # χάθηκε το ίντερνετ, ξαναδοκιμάζω
                continue
            for update in updates:
                self.next_update = update["update_id"] + 1
                message = update.get("message", {})
                if "text" in message:
                    yield message["chat"]["id"], message["text"].strip()

    def listen(self):
        """Περιμένει το επόμενο δικό σου μήνυμα και αγνοεί όλους τους άλλους."""
        if self.waiting:
            text, self.waiting = self.waiting, None
            return text
        for chat, text in self.messages():
            if chat == self.chat:
                return text

    def show(self, *words, end="\n", **ignored):
        """Παίρνει τη θέση του print."""
        self.unfinished += " ".join(str(word) for word in words) + end
        if end != "\n":
            return
        text = self.unfinished.strip().removeprefix("Roger:").strip()
        self.unfinished = ""
        if text:
            try:
                self.call("sendMessage", chat_id=self.chat, text=text[:4000])
            except OSError as error:
                print("Δεν στάλθηκε το μήνυμα:", error)

    def ask(self, question):
        """Παίρνει τη θέση του input."""
        self.show(question)
        asked = time.time()
        text = self.listen()
        if time.time() - asked > 15 * 60:
            self.waiting = text
            raise TooLate
        return text


def connect():
    """Την πρώτη φορά ζητάει το token και μαθαίνει ποια συνομιλία είναι η δική σου."""
    if SETTINGS.exists():
        saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        return Phone(saved["token"], saved["chat"])
    phone = Phone(input("Κόλλησε το token από το BotFather: ").strip())
    name = phone.call("getMe")["username"]
    code = str(secrets.randbelow(900000) + 100000)
    print(f"Στείλε στο @{name} από το κινητό σου τον αριθμό {code}")
    for chat, text in phone.messages():
        if text == code:
            phone.chat = chat
            break
    SETTINGS.write_text(json.dumps({"token": phone.token, "chat": phone.chat}), encoding="utf-8")
    phone.show("Συνδεθήκαμε! Γράψε μου ό,τι θέλεις, ή /βοήθεια.")
    return phone


def push(text):
    """Στέλνει κάτι στο κινητό χωρίς να το έχεις ζητήσει."""
    if SETTINGS.exists():
        saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        Phone(saved["token"], saved["chat"]).show(text)


def main():
    config = json.loads((roger.HERE / "config.json").read_text(encoding="utf-8-sig"))
    brain = OllamaBrain(config)
    try:
        phone = connect()
    except urllib.error.HTTPError:
        print("Το Telegram δεν δέχτηκε το token. Ξανατρέξε το και κόλλησέ το ολόκληρο.")
        return
    # Από εδώ και κάτω, ό,τι τύπωνε ή ρωτούσε ο Roger στο τερματικό πάει στο κινητό.
    roger.print, roger.input = phone.show, phone.ask
    print("Ακούω το κινητό σου. Με Ctrl+C σταματάω.")
    while True:
        line = phone.listen()
        if line == "/start":
            line = "/βοήθεια"
        try:
            roger.handle(config, brain, Memory(roger.HERE / "memory.json"), line)
        except TooLate:
            phone.show("Άφησα την παλιά ερώτηση, γιατί πέρασε ώρα.")
        except Exception as error:
            phone.show(f"Κάτι χάλασε: {error}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nΤα λέμε!")
