import os, json, tempfile
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import sounddevice as sd
import vosk
from deep_translator import GoogleTranslator
import pyttsx3
from gtts import gTTS
import speech_recognition as sr

# -----------------------------
language_models = {
    "en": "vosk-model-small-en-us-0.15",
    "hi": "vosk-model-small-hi-0.22",
    "fr": "vosk-model-fr-0.22",
    "ar": "vosk-model-ar-0.22-linto-1.1.0",
    "ja": "vosk-model-small-ja-0.22",
    "ta": None   # Tamil handled via Google fallback
}

def record_audio(duration=5, samplerate=16000):
    """Record fixed duration audio and return bytes"""
    data = sd.rec(int(duration * samplerate), samplerate=samplerate,
                  channels=1, dtype='int16')
    sd.wait()
    return data.tobytes()

def recognize_voice(src_lang):
    """Recognize speech for 5s and return text"""
    # Tamil via Google
    if src_lang == "ta":
        r = sr.Recognizer()
        audio_bytes = record_audio()
        audio_data = sr.AudioData(audio_bytes, 16000, 2)
        try:
            return r.recognize_google(audio_data, language="ta-IN")
        except Exception as e:
            messagebox.showerror("Error", f"Tamil recognition failed: {e}")
            return ""

    # Other languages
    model_path = language_models.get(src_lang)
    if not model_path or not os.path.isdir(model_path):
        # fallback to Google
        r = sr.Recognizer()
        audio_bytes = record_audio()
        audio_data = sr.AudioData(audio_bytes, 16000, 2)
        try:
            return r.recognize_google(audio_data, language=src_lang)
        except Exception as e:
            messagebox.showerror("Error", f"Recognition failed: {e}")
            return ""

    # Vosk recognition
    try:
        model = vosk.Model(model_path)
        rec = vosk.KaldiRecognizer(model, 16000)
    except Exception as e:
        messagebox.showerror("Error", f"Vosk model load failed: {e}")
        return ""

    audio_bytes = record_audio()
    rec.AcceptWaveform(audio_bytes)
    try:
        return json.loads(rec.Result()).get("text", "")
    except:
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
    text = (text or "").strip()
    if not text:
        messagebox.showwarning("Speak", "No translated text to speak.")
        return
    if lang.lower() != 'en':
        try:
            tts = gTTS(text=text, lang=lang)
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
            tmp.close()
            tts.save(tmp.name)
            from playsound import playsound
            playsound(tmp.name)
            os.remove(tmp.name)
            return
        except Exception as e:
            messagebox.showerror("Error", f"gTTS failed: {e}")
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        messagebox.showerror("Error", f"pyttsx3 failed: {e}")

# -----------------------------
root = tk.Tk()
root.title("Smart Glass - Offline Translation")
root.geometry("900x600")

def show_frame(frame):
    frame.tkraise()

# -----------------------------
start_frame = tk.Frame(root)
mode_frame = tk.Frame(root)
function_frame = tk.Frame(root)

for frame in (start_frame, mode_frame, function_frame):
    frame.grid(row=0, column=0, sticky='nsew')

# -----------------------------
# Start Screen
tk.Label(start_frame, text="SMART GLASS FOR LANGUAGE TRANSLATION", font=("Helvetica", 20, "bold")).pack(pady=40)
tk.Label(start_frame, text="Real-time multi-language translation (Offline)", font=("Helvetica", 14)).pack(pady=10)
ttk.Button(start_frame, text="Start", command=lambda: show_frame(mode_frame)).pack(pady=20)

# -----------------------------
# Mode Selection
tk.Label(mode_frame, text="Choose Translation Mode", font=("Helvetica", 18)).pack(pady=30)
ttk.Button(mode_frame, text="Text ➡ Text", command=lambda: set_mode("text2text")).pack(pady=15)
ttk.Button(mode_frame, text="Voice ➡ Text", command=lambda: set_mode("voice2text")).pack(pady=10)
ttk.Button(mode_frame, text="Voice ➡ Voice", command=lambda: set_mode("voice2voice")).pack(pady=10)
ttk.Button(mode_frame, text="Text ➡ Voice", command=lambda: set_mode("text2voice")).pack(pady=10)

# -----------------------------
# Function Screen
mode_var = tk.StringVar()
src_lang = tk.StringVar(value="en")
tgt_lang = tk.StringVar(value="hi")

tk.Label(function_frame, text="Source Language").grid(row=0, column=0)
tk.Entry(function_frame, textvariable=src_lang).grid(row=0, column=1)
tk.Label(function_frame, text="Target Language").grid(row=0, column=2)
tk.Entry(function_frame, textvariable=tgt_lang).grid(row=0, column=3)

# Recognized box
tk.Label(function_frame, text="Recognized text").grid(row=1, column=0, columnspan=2, padx=10, pady=(10,0), sticky="w")
recognized_text = scrolledtext.ScrolledText(function_frame, width=45, height=10)
recognized_text.grid(row=2, column=0, columnspan=2, padx=10, pady=10)

# Translated box
tk.Label(function_frame, text="Translated text").grid(row=1, column=2, columnspan=2, padx=10, pady=(10,0), sticky="w")
translated_text = scrolledtext.ScrolledText(function_frame, width=45, height=10)
translated_text.grid(row=2, column=2, columnspan=2, padx=10, pady=10)

status_label = tk.Label(function_frame, text="", fg="red")
status_label.grid(row=3, column=0, columnspan=4, pady=10)

buttons_frame = tk.Frame(function_frame)
buttons_frame.grid(row=4, column=0, columnspan=4, pady=10)

start_rec_btn = ttk.Button(buttons_frame, text="Start Recording", command=lambda: start_recording())
run_btn = ttk.Button(buttons_frame, text="Run", command=lambda: run_translation())
run_speak_btn = ttk.Button(buttons_frame, text="Run + Speak", command=lambda: run_and_speak())

ttk.Button(function_frame, text="Back", command=lambda: show_frame(mode_frame)).grid(row=5, column=0, columnspan=4, pady=10)

def clear_boxes():
    recognized_text.delete("1.0", tk.END)
    translated_text.delete("1.0", tk.END)
    status_label.config(text="")

def set_mode(m):
    mode_var.set(m)
    clear_boxes()
    for widget in buttons_frame.winfo_children():
        widget.grid_forget()

    if m == "voice2text":
        start_rec_btn.grid(row=0, column=0, padx=5)
        run_btn.grid(row=0, column=1, padx=5)

    elif m == "voice2voice":
        start_rec_btn.grid(row=0, column=0, padx=5)
        run_speak_btn.grid(row=0, column=1, padx=5)

    elif m == "text2text":
        run_btn.grid(row=0, column=0, padx=5)

    elif m == "text2voice":
        run_speak_btn.grid(row=0, column=0, padx=5)

    show_frame(function_frame)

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
    # Speak immediately after translation
    speak(translated, tgt)

# Show first screen and run
show_frame(start_frame)
root.mainloop()