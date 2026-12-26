"""Το «μυαλό» του Roger: μιλάει με το μοντέλο μέσω Ollama."""
import json
import queue, threading
import urllib.error
import urllib.request


class BrainError(Exception):
    """Πρόβλημα με το μοντέλο, με μήνυμα που μπορεί να διαβάσει ο χρήστης."""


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

    def answer(self, messages):
        box = queue.Queue()
        
        def listen():
            try:
                for text in self._stream(messages):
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
    
    def _stream(self, messages):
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
