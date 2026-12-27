"""Τα «μάτια» του Roger: κοιτάει την οθόνη μόνο όταν του το ζητάς."""
import base64
import ctypes
import io

from PIL import ImageGrab


def window_title():
    """Ο τίτλος του παραθύρου που είναι μπροστά."""
    text = ctypes.create_unicode_buffer(300)
    window = ctypes.windll.user32.GetForegroundWindow()
    ctypes.windll.user32.GetWindowTextW(window, text, 300)
    return text.value


def picture():
    """Φωτογραφίζει την οθόνη χωρίς να γράψει αρχείο στον δίσκο."""
    image = ImageGrab.grab().convert("RGB")
    image.thumbnail((1280, 1280))
    box = io.BytesIO()
    image.save(box, "JPEG", quality=85)
    return base64.b64encode(box.getvalue()).decode("ascii")