# full_app.py
import os
import json
import tempfile
import tkinter as tk
from tkinter import scrolledtext, messagebox
import sounddevice as sd
import vosk
from deep_translator import GoogleTranslator
import pyttsx3
from gtts import gTTS
import speech_recognition as sr
from playsound import playsound

# -----------------------------
# Colors to match your image (deep navy)
NAVY = "#00008B"
WHITE = "#FFFFFF"
BG = "#FFFFFF"

# -----------------------------
# keep same vosk model mapping you used originally
language_models = {
    "en": "vosk-model-small-en-us-0.15",
    "hi": "vosk-model-small-hi-0.22",
    "fr": "vosk-model-fr-0.22",
    "ar": "vosk-model-ar-0.22-linto-1.1.0",
    "ja": "vosk-model-small-ja-0.22",
    "ta": None   # Tamil handled via Google fallback
}

# -----------------------------
def record_audio(duration=5, samplerate=16000):
    """Record fixed duration audio and return bytes"""
    data = sd.rec(int(duration * samplerate), samplerate=samplerate,
                  channels=1, dtype='int16')
    sd.wait()
    return data.tobytes()

def recognize_voice(src_lang):
    """Recognize speech for 5s and return text"""
    # Tamil via Google (fallback)
    if src_lang == "ta":
        r = sr.Recognizer()
        audio_bytes = record_audio()
        # sample_rate 16000, sample_width 2 bytes (int16)
        audio_data = sr.AudioData(audio_bytes, 16000, 2)
        try:
            return r.recognize_google(audio_data, language="ta-IN")
        except Exception as e:
            messagebox.showerror("Error", f"Tamil recognition failed: {e}")
            return ""

    # Other languages: prefer local Vosk model if available
    model_path = language_models.get(src_lang)
    if not model_path or not os.path.isdir(model_path):
        # fallback to Google online recognizer
        r = sr.Recognizer()
        audio_bytes = record_audio()
        audio_data = sr.AudioData(audio_bytes, 16000, 2)
        try:
            return r.recognize_google(audio_data, language=src_lang)
        except Exception as e:
            messagebox.showerror("Error", f"Recognition failed: {e}")
            return ""

    # Vosk recognition (offline)
    try:
        model = vosk.Model(model_path)
        rec = vosk.KaldiRecognizer(model, 16000)
    except Exception as e:
        messagebox.showerror("Error", f"Vosk model load failed: {e}")
        return ""

    audio_bytes = record_audio()
    # Vosk accepts raw bytes (int16)
    rec.AcceptWaveform(audio_bytes)
    try:
        return json.loads(rec.Result()).get("text", "")
    except Exception:
        return ""

def translate_text(text, src_lang, target_lang):
    text = (text or "").strip()
    if not text:
        return ""
    try:
        return GoogleTranslator(source=src_lang, target=target_lang).translate(text)
    except Exception as e:
        messagebox.showerror("Error", f"Translation failed: {e}")
        return ""

def speak(text, lang="en"):
    """
    Primary: use gTTS for non-en languages (internet required) and play mp3.
    Fallback: pyttsx3 (offline) if gTTS/playsound fails.
    """
    text = (text or "").strip()
    if not text:
        messagebox.showwarning("Speak", "No translated text to speak.")
        return

    # If target language isn't English, try gTTS first (will handle pronunciation)
    if lang.lower() != 'en':
        try:
            tts = gTTS(text=text, lang=lang)
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
            tmp.close()   # important so gTTS can write to it on Windows
            tts.save(tmp.name)
            # playsound is blocking; ensure correct version (playsound==1.2.2 recommended)
            playsound(tmp.name)
            os.remove(tmp.name)
            return
        except Exception as e:
            # don't fail hard — fall back to pyttsx3
            print("gTTS playback failed, falling back to pyttsx3:", e)

    # Fallback for English or if gTTS failed
    try:
        engine = pyttsx3.init()
        # tune rate/voice if you want:
        engine.setProperty('rate', 150)
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        messagebox.showerror("Error", f"pyttsx3 failed: {e}")

# -----------------------------
# UI: match your requested image colors & layout
root = tk.Tk()
root.title("Smart Glass - Offline Translation")
root.geometry("900x600")
root.configure(bg=BG)

def show_frame(frame):
    frame.tkraise()

start_frame = tk.Frame(root, bg=BG)
mode_frame = tk.Frame(root, bg=BG)
function_frame = tk.Frame(root, bg=BG)

for frame in (start_frame, mode_frame, function_frame):
    frame.grid(row=0, column=0, sticky='nsew')

# Start Screen
tk.Label(start_frame, text="SMART GLASS FOR LANGUAGE TRANSLATION",
         font=("Helvetica", 22, "bold"),
         fg=NAVY, bg=BG).pack(pady=60)

tk.Label(start_frame, text="Real-time Multi-Language Translation System",
         font=("Helvetica", 14),
         fg="black", bg=BG).pack(pady=5)

tk.Button(start_frame, text="START",
          font=("Helvetica", 13, "bold"),
          bg=NAVY, fg=WHITE,
          width=20, height=2,
          command=lambda: show_frame(mode_frame)).pack(pady=30)

# Mode Selection (buttons in a column like your screenshot)
tk.Label(mode_frame, text="Choose Translation Mode",
         font=("Helvetica", 20, "bold"),
         fg=NAVY, bg=BG).pack(pady=30)

def navy_button(parent, text, cmd):
    return tk.Button(parent, text=text,
                     font=("Helvetica", 13, "bold"),
                     bg=NAVY, fg=WHITE,
                     width=30, height=2,
                     command=cmd)

navy_button(mode_frame, "Text ➝ Text", lambda: set_mode("text2text")).pack(pady=8)
navy_button(mode_frame, "Voice ➝ Text", lambda: set_mode("voice2text")).pack(pady=8)
navy_button(mode_frame, "Voice ➝ Voice", lambda: set_mode("voice2voice")).pack(pady=8)
navy_button(mode_frame, "Text ➝ Voice", lambda: set_mode("text2voice")).pack(pady=8)

# Function Screen setup
mode_var = tk.StringVar()
src_lang = tk.StringVar(value="en")
tgt_lang = tk.StringVar(value="hi")

tk.Label(function_frame, text="Source Language", bg=BG).grid(row=0, column=0, pady=8, padx=6, sticky='w')
tk.Entry(function_frame, textvariable=src_lang).grid(row=0, column=1, pady=8, padx=6, sticky='w')
tk.Label(function_frame, text="Target Language", bg=BG).grid(row=0, column=2, pady=8, padx=6, sticky='w')
tk.Entry(function_frame, textvariable=tgt_lang).grid(row=0, column=3, pady=8, padx=6, sticky='w')

tk.Label(function_frame, text="Recognized text", bg=BG).grid(row=1, column=0, columnspan=2, padx=10, pady=(10,0), sticky="w")
recognized_text = scrolledtext.ScrolledText(function_frame, width=45, height=10)
recognized_text.grid(row=2, column=0, columnspan=2, padx=10, pady=10)

tk.Label(function_frame, text="Translated text", bg=BG).grid(row=1, column=2, columnspan=2, padx=10, pady=(10,0), sticky="w")
translated_text = scrolledtext.ScrolledText(function_frame, width=45, height=10)
translated_text.grid(row=2, column=2, columnspan=2, padx=10, pady=10)

status_label = tk.Label(function_frame, text="", fg="red", bg=BG)
status_label.grid(row=3, column=0, columnspan=4, pady=6)

buttons_frame = tk.Frame(function_frame, bg=BG)
buttons_frame.grid(row=4, column=0, columnspan=4, pady=10)

start_rec_btn = tk.Button(buttons_frame, text="START RECORDING",
                          bg=NAVY, fg=WHITE, width=20, height=2,
                          command=lambda: start_recording())

run_btn = tk.Button(buttons_frame, text="RUN TRANSLATION",
                    bg=NAVY, fg=WHITE, width=20, height=2,
                    command=lambda: run_translation())

run_speak_btn = tk.Button(buttons_frame, text="RUN & SPEAK",
                          bg=NAVY, fg=WHITE, width=20, height=2,
                          command=lambda: run_and_speak())

tk.Button(function_frame, text="⬅ BACK",
          bg=NAVY, fg=WHITE, width=12,
          command=lambda: show_frame(mode_frame)).grid(row=5, column=0, columnspan=4, pady=12)

# -----------------------------
def clear_boxes():
    recognized_text.delete("1.0", tk.END)
    translated_text.delete("1.0", tk.END)
    status_label.config(text="")

def set_mode(m):
    mode_var.set(m)
    clear_boxes()
    # hide all then show needed
    for w in buttons_frame.winfo_children():
        w.pack_forget()

    if m == "voice2text":
        start_rec_btn.pack(side="left", padx=6)
        run_btn.pack(side="left", padx=6)
    elif m == "voice2voice":
        start_rec_btn.pack(side="left", padx=6)
        run_speak_btn.pack(side="left", padx=6)
    elif m == "text2text":
        run_btn.pack(side="left", padx=6)
    elif m == "text2voice":
        run_speak_btn.pack(side="left", padx=6)

    show_frame(function_frame)

# -----------------------------
# Keep your original microphone + recognition approach where it worked
def start_recording():
    src = src_lang.get()
    status_label.config(text="🎤 Recording 5s... Please speak")
    root.update()
    text = recognize_voice(src)
    if not text:
        status_label.config(text="⚠️ No speech detected")
        return
    status_label.config(text="✅ Recording complete")
    recognized_text.delete("1.0", tk.END)
    recognized_text.insert(tk.END, text)

def run_translation():
    src = src_lang.get()
    tgt = tgt_lang.get()
    original = recognized_text.get("1.0", tk.END).strip()
    if not original:
        status_label.config(text="⚠️ No recognized text. Click Start Recording first.")
        return
    translated = translate_text(original, src, tgt)
    translated_text.delete("1.0", tk.END)
    translated_text.insert(tk.END, translated)

def run_and_speak():
    src = src_lang.get()
    tgt = tgt_lang.get()
    original = recognized_text.get("1.0", tk.END).strip()
    if not original:
        status_label.config(text="⚠️ No recognized text. Click Start Recording first.")
        return
    translated = translate_text(original, src, tgt)
    translated_text.delete("1.0", tk.END)
    translated_text.insert(tk.END, translated)
    # Speak immediately after translation using your working speak()
    speak(translated, tgt)
    status_label.config(text="🔊 Spoken")

# -----------------------------
show_frame(start_frame)
root.mainloop()
