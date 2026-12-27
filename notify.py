import json
import secrets
import urllib.request
from pathlib import Path

TOPIC_FILE = Path(__file__).with_name("phone_topic.txt")


def get_topic():
    if not TOPIC_FILE.exists():
        TOPIC_FILE.write_text("roger-" + secrets.token_hex(8), encoding="utf-8")
    return TOPIC_FILE.read_text(encoding="utf-8").strip()


def send(message, title="Roger"):
    data = {"topic": get_topic(), "title": title, "message": message}
    body = json.dumps(data).encode("utf-8")
    request = urllib.request.Request("https://ntfy.sh/", data=body)
    urllib.request.urlopen(request, timeout=10).close()


if __name__ == "__main__":
    print("Το κρυφό σου κανάλι:", get_topic())
    input("Γράψου σε αυτό από το κινητό και μετά πάτα Enter...")
    send("Γεια σου jason! Με βλέπεις;")
    print("Το έστειλα!")