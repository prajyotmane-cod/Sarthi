# Sarthi

Sarthi is a voice-controlled Windows assistant built with Python. You can speak to it to open and close apps, search the web and YouTube, control the volume, check the time, and chat with it using the Gemini API.

## Features

- Open and close apps (Notepad, Chrome, Edge, Calculator)
- Search on Google and YouTube
- Volume up, volume down and mute
- Tell the current time
- Chat using the Gemini API

## Setup

1. Clone this repository or download the folder.
2. Create a virtual environment: `python -m venv venv`
3. Activate it: `venv\Scripts\activate`
4. Install the libraries: `pip install SpeechRecognition PyAudio pyttsx3 pyautogui google-genai gtts`
5. Get a free API key from Google AI Studio, and save only the key in a file named `key.txt`.
6. Run it: `python sarthi.py`

## Note

The API key (`key.txt`) and the `venv` folder are not uploaded to GitHub, because they are listed in `.gitignore`.