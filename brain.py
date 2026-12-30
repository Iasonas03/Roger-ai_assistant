"""Το «μυαλό» του Roger: μιλάει με το μοντέλο μέσω Ollama."""
import json
import queue, threading
import urllib.error
import urllib.request


class BrainError(Exception):
    """Πρόβλημα με το μοντέλο, με μήνυμα που μπορεί να διαβάσει ο χρήστης."""

TASK_FORM = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "day": {"type": "string"},
        "duration": {"type": "string"},
    },
    "required": ["title", "day", "duration"],
}

TASKS_FORM = {
    "type": "object",
    "properties": {"tasks": {"type": "array", "items": TASK_FORM}},
    "required": ["tasks"],
}

TASK_HELP = """Ο χρήστης ζητάει να θυμάσαι μία ή περισσότερες εργασίες, ίσως με ορθογραφικά λάθη,
σε greeklish ή στα αγγλικά. Βάλε κάθε εργασία ξεχωριστά στη λίστα tasks. Γράψε με σωστή ορθογραφία:
- title: τι πρέπει να κάνει, σύντομα. Αν έγραψε αγγλικά, στα αγγλικά. Αλλιώς στα ελληνικά.
- day: πάντα στα ελληνικά, σήμερα, αύριο, μεθαύριο, όνομα ημέρας ή ημερομηνία όπως 15/1. Κενό αν δεν λέει.
- duration: όπως 2ω ή 45λ. Κενό αν δεν λέει.
Η μέρα και η διάρκεια ισχύουν μόνο για την εργασία που τις λέει.
Παράδειγμα: «θυμισε μου την πεμτη να διαβασω φυσικι για 2 ορες»
{"tasks": [{"title": "διάβασμα φυσικής", "day": "Πέμπτη", "duration": "2ω"}]}
Παράδειγμα: «βαλε να παρω τιλεφονο τον γιατρο και μεχρι 15/1 να στειλω την αναφορα»
{"tasks": [{"title": "τηλέφωνο στον γιατρό", "day": "", "duration": ""},
{"title": "αποστολή αναφοράς", "day": "15/1", "duration": ""}]}
Παράδειγμα: «remind me tomorrow to buy milk»
{"tasks": [{"title": "buy milk", "day": "αύριο", "duration": ""}]}"""

DONE_FORM = {
    "type": "object",
    "properties": {
        "number": {"type": "integer"},
        "duration": {"type": "string"},
    },
    "required": ["number", "duration"],
}

DONE_HELP = """Ο χρήστης λέει ότι τελείωσε μια εργασία, ίσως με ορθογραφικά λάθη.
- number: ο αριθμός της εργασίας από τη λίστα. 0 αν δεν ταιριάζει καμία.
- duration: πόση ώρα του πήρε, όπως 1ω30 ή 45λ. Κενό αν δεν λέει.
Παράδειγμα, αν η λίστα έχει «7. διάβασμα φυσικής»:
«τελιωσα τη φυσικι, μου πηρε μιαμιση ορα»
{"number": 7, "duration": "1ω30"}
Η λίστα:
"""

class OllamaBrain:
    def __init__(self, config):
        self.config = config
        self.url = config["ollama_url"].rstrip("/")
        # Το Ollama τρέχει τοπικά, άρα αγνοούμε τυχόν proxy του συστήματος.
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def problem(self):
        """Επιστρέφει None αν όλα είναι έτοιμα, αλλιώς τι λείπει."""
        try:
            with self.http.open(self.url + "/api/tags", timeout=3) as reply:
                models = [m["name"] for m in json.load(reply).get("models", [])]
        except (OSError, ValueError):
            return "Δεν βρίσκω το Ollama. Είναι ανοιχτό;"
        model = self.config["model"]
        if model not in models and model + ":latest" not in models:
            return f"Το μοντέλο {model} δεν έχει κατέβει ακόμη."
        return None

    def answer(self, messages, **extra):
        box = queue.Queue()
        
        def listen():
            try:
                for text in self._stream(messages, **extra):
                    box.put(text)
                box.put(None)
            except Exception as error:
                box.put(error)

        threading.Thread(target=listen, daemon=True).start()
        
        while True:
            try:
                piece = box.get(timeout=0.2)
            except queue.Empty:
                continue
            if piece is None:
                return 
            if isinstance(piece, Exception):
                raise piece
            yield piece
    
    def fill_form(self, sentence, help_text, form):
        """Ζητάει από το μοντέλο να συμπληρώσει μια φόρμα από μια πρόταση."""
        messages = [{"role": "system", "content": help_text},
                    {"role": "user", "content": sentence}]
        text = "".join(self.answer(messages, format=form))
        try:
            return json.loads(text)
        except ValueError as error:
            raise BrainError("Δεν κατάλαβα τι εννοείς.") from error
    
    def _stream(self, messages, **extra):
        """Δίνει την απάντηση κομμάτι κομμάτι, όπως τη γράφει το μοντέλο."""
        
        body = json.dumps({
            
            "model": self.config["model"],
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": self.config["temperature"],
                "num_ctx": self.config["context_tokens"],
                "num_predict": self.config["max_answer_tokens"],
            },
            **extra,
        }).encode("utf-8")
        
        request = urllib.request.Request(
            self.url + "/api/chat", body, {"Content-Type": "application/json"})
        finished = False
        
        try:
            # Το πρώτο φόρτωμα του μοντέλου μπορεί να αργήσει.
            with self.http.open(request, timeout=300) as reply:
                for line in reply:
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    if "error" in event:
                        raise BrainError(f"Το Ollama απάντησε: {event['error']}")
                    text = event.get("message", {}).get("content", "")
                    if text:
                        yield text
                    finished = finished or event.get("done", False)
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")
            raise BrainError(f"Το Ollama απάντησε {error.code}: {detail}") from error
        except (OSError, ValueError) as error:
            raise BrainError(f"Χάθηκε η σύνδεση με το Ollama: {error}") from error
        if not finished:
            raise BrainError("Η απάντηση κόπηκε στη μέση.")
