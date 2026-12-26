import os

import re
import json
import subprocess
import webbrowser
import datetime
import difflib
import urllib.parse

import time
import tempfile
import shutil

import speech_recognition as sr
import pyttsx3
import pyautogui
from gtts import gTTS
import ctypes
from google import genai


# ---------- Settings ----------
ASSISTANT_NAME = "Sarthi"
GEMINI_MODEL = "gemini-3.5-flash-lite"  # agar "model not found" aaye to yahan naam badal dena
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(BASE_DIR, "key.txt")

# Sirf yahi apps khul/band ho sakte hain (safety ke liye)
APPS = {
    "notepad": "notepad.exe",
    "chrome": "chrome.exe",
    "edge": "msedge.exe",
    "calculator": "CalculatorApp.exe",
}

ALLOWED_ACTIONS = {
    "open_app", "close_app", "search_web", "play_youtube",
    "volume_up", "volume_down", "mute", "time", "chat",
}


# ---------- Voice output ----------
# Google gTTS awaaz (internet chahiye). Hinglish ke liye "hi" theek hai.
# English jyada ho to "en" try karna.
VOICE_LANG = "hi"

engine = pyttsx3.init()  # fallback ke liye
REPLY_AUDIO = os.path.join(tempfile.gettempdir(), "sarthi_reply.mp3")


def _save_neural_voice(text):
    gTTS(text=text, lang=VOICE_LANG).save(REPLY_AUDIO)


SPEED = 1.15  # 1.0 = normal, 1.15 = thoda tez. Ye ffmpeg chahiye, nahi to normal speed chalegi


def _speed_up(path):
    if SPEED == 1.0 or not shutil.which("ffmpeg"):
        return path
    fast_path = path.replace(".mp3", "_fast.mp3")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path,
                    "-filter:a", f"atempo={SPEED}", fast_path], check=True)
    return fast_path


def _play_mp3_windows(path):
    """Windows ke built-in MCI player se mp3 chalao, poora khatam hone tak ruko."""
    mci = ctypes.windll.winmm.mciSendStringW
    mci("close sarthi_audio", None, 0, 0)
    err = mci(f'open "{path}" type mpegvideo alias sarthi_audio', None, 0, 0)
    if err:
        raise RuntimeError(f"Windows player open error: {err}")
    try:
        mci("play sarthi_audio wait", None, 0, 0)
    finally:
        mci("close sarthi_audio", None, 0, 0)


def speak(text):
    print(f"{ASSISTANT_NAME}: {text}")
    try:
        _save_neural_voice(text)  # file poori tarah save hone ke baad hi aage badhega
        _play_mp3_windows(_speed_up(REPLY_AUDIO))
    except Exception as e:
        print("Neural voice nahi chali, pyttsx3 use ho raha hai:", e)
        engine.say(text)
        engine.runAndWait()


# ---------- Voice input ----------
recognizer = sr.Recognizer()

def listen():
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            print("Listening...")
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
    except sr.WaitTimeoutError:
        return ""

    for lang in ("en-IN", "hi-IN", "mr-IN"):
        try:
            return recognizer.recognize_google(audio, language=lang).lower()
        except sr.UnknownValueError:
            continue
        except sr.RequestError:
            speak("Internet connection check karo.")
            return ""
    return ""

# ---------- Gemini (LLM) ----------
def load_api_key():
    with open(KEY_FILE, "r", encoding="utf-8") as f:
        return f.read().strip()


client = genai.Client(api_key=load_api_key())


def ask_llm(command):
    prompt = f"""You control a Windows PC assistant named {ASSISTANT_NAME}.
Convert the user's request into ONE JSON object with these keys:
"action": one of {sorted(ALLOWED_ACTIONS)}
"target": app name (only for open_app/close_app), or search/song text, or "" if not needed
"reply": a short friendly reply in the SAME language the user spoke (English, Hindi, Marathi, or Hinglish). Match their language exactly.
Return only the JSON, no other text.

User said: {command}"""
    response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
    match = re.search(r"\{.*\}", response.text, re.S)
    return json.loads(match.group(0)) if match else None


# ---------- Actions ----------
FILLER_WORDS = {"the", "a", "an", "app", "please", "karo", "kar", "do", "ko", "wala", "wali"}
PRONOUNS = {"", "it", "that", "this"}
last_app = None  # aakhri khola hua app, "close it" ke liye


def clean_name(text):
    return " ".join(w for w in text.split() if w not in FILLER_WORDS).strip()


def match_app(text):
    """Thodi galat awaaz ho to bhi sahi app dhoondho (jaise 'd notepad')."""
    name = clean_name(text)
    if name in APPS:
        return name
    close = difflib.get_close_matches(name, APPS.keys(), n=1, cutoff=0.6)
    return close[0] if close else None


def open_app(text):
    global last_app
    name = match_app(text)
    if not name:
        speak(f"{clean_name(text)} is list mein nahi hai.")
        return
    try:
        os.startfile(APPS[name])
        last_app = name
        speak(f"{name} khol diya.")
    except OSError:
        speak(f"{name} nahi khul paya.")


def close_app(text):
    global last_app
    if clean_name(text) in PRONOUNS:
        name = last_app
        if not name:
            speak("Pehle koi app khulwao, phir bolo band karo.")
            return
    else:
        name = match_app(text)
    if not name:
        speak(f"{clean_name(text)} band karne ki permission nahi hai.")
        return
    result = subprocess.run(["taskkill", "/IM", APPS[name], "/F"],
                            capture_output=True, text=True)
    if result.returncode == 0:
        speak(f"{name} band kar diya.")
        if last_app == name:
            last_app = None
    else:
        speak(f"{name} chal hi nahi raha tha.")


def search_web(query):
    url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)
    webbrowser.open(url)
    speak(f"{query} ka search khol diya.")


def play_youtube(query):
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
    webbrowser.open(url)
    speak(f"YouTube par {query} khol diya.")


def run_llm_action(data):
    action = data.get("action", "")
    target = (data.get("target") or "").strip()
    reply = data.get("reply") or ""

    if action not in ALLOWED_ACTIONS:
        speak("Ye kaam abhi main nahi kar sakta.")
    elif action == "open_app":
        open_app(target)
    elif action == "close_app":
        close_app(target)
    elif action == "search_web":
        search_web(target)
    elif action == "play_youtube":
        play_youtube(target)
    elif action == "volume_up":
        pyautogui.press("volumeup", presses=5)
        speak("Volume badha diya.")
    elif action == "volume_down":
        pyautogui.press("volumedown", presses=5)
        speak("Volume kam kar diya.")
    elif action == "mute":
        pyautogui.press("volumemute")
        speak("Mute kar diya.")
    elif action == "time":
        speak(datetime.datetime.now().strftime("%I:%M %p"))
    elif action == "chat":
        speak(reply or "Samajh gaya.")


# ---------- Command handling ----------
def handle(command):
    """Return False when the assistant should stop."""
    if not command:
        return True

    STOP_PHRASES = ("stop", "off ho jao", "band ho jao", "bye", "exit", "quit")
    if any(p in command for p in STOP_PHRASES):
        speak("Theek hai, band ho raha hoon.")
        return False

    # Pehle simple rules (fast, offline, bina Gemini ke)
    if command.startswith("open "):
        open_app(command[5:].strip())
    elif command.startswith("close "):
        close_app(command[6:].strip())
    elif command.startswith("search "):
        search_web(command[7:].strip())
    elif command.startswith("play "):
        play_youtube(command[5:].strip())
    elif "volume up" in command:
        run_llm_action({"action": "volume_up"})
    elif "volume down" in command:
        run_llm_action({"action": "volume_down"})
    elif "mute" in command:
        run_llm_action({"action": "mute"})
    elif "time" in command:
        run_llm_action({"action": "time"})
    else:
        # Baaki sab Gemini se samjhega
        try:
            data = ask_llm(command)
        except Exception as e:
            print("LLM error:", e)
            speak("Gemini se jawab nahi aaya. Key ya internet check karo.")
            return True
        if not data:
            speak("Samajh nahi aaya, dobara bolo.")
        else:
            run_llm_action(data)
    return True


if __name__ == "__main__":
    speak(f"{ASSISTANT_NAME} ready hai.")
    running = True
    while running:
        command = listen()
        print("You:", command)
        running = handle(command)
