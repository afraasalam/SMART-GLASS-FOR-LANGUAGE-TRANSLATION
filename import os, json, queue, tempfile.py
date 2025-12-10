import os, json, queue, tempfile, time
import vosk, sounddevice as sd
import numpy as np
from deep_translator import GoogleTranslator
import pyttsx3
from gtts import gTTS
import speech_recognition as sr

# -----------------------------
# Installed Vosk models
language_models = {
    "en": "vosk-model-small-en-us-0.15",
    "hi": "vosk-model-small-hi-0.22",
    "fr": "vosk-model-fr-0.22",
    "ar": "vosk-model-ar-0.22-linto-1.1.0",
    "ja": "vosk-model-small-ja-0.22"   # Japanese
    # Tamil handled separately via Google Speech API
}

audio_q = queue.Queue()
def sd_callback(indata, frames, t, status):
    if status:
        print("⚠️", status)
    try:
        audio_q.put(indata.tobytes())
    except Exception:
        audio_q.put(bytes(indata))

def record_audio(duration=5, samplerate=16000):
    num_frames = int(duration * samplerate)
    data = sd.rec(frames=num_frames, samplerate=samplerate, channels=1, dtype='int16')
    sd.wait()
    if isinstance(data, np.ndarray):
        return data.tobytes()
    return bytes(data)

# -----------------------------
# Recognition
def recognize_voice(src_lang):
    # Tamil handled via Google Speech API fallback
    if src_lang == "ta":
        r = sr.Recognizer()
        print("🎤 Recording Tamil (5s)...")
        audio_bytes = record_audio(duration=5, samplerate=16000)
        audio_data = sr.AudioData(audio_bytes, 16000, 2)
        try:
            return r.recognize_google(audio_data, language="ta-IN")
        except sr.RequestError as e:
            print("❗ Google Speech API request failed:", e)
            return ""
        except sr.UnknownValueError:
            print("❗ Google Speech could not understand audio")
            return ""

    # Japanese: try Vosk first, fallback to Google
    if src_lang == "ja":
        model_path = language_models.get('ja')
        if model_path and os.path.isdir(model_path):
            try:
                model = vosk.Model(model_path)
                rec = vosk.KaldiRecognizer(model, 16000)
            except Exception as e:
                print("❗ Failed to load Vosk Japanese model:", e)
            else:
                print("🎤 Speak now (Japanese, using Vosk)...")
                try:
                    while True:
                        audio_q.get_nowait()
                except queue.Empty:
                    pass
                with sd.RawInputStream(samplerate=16000, blocksize=8000,
                                       dtype="int16", channels=1,
                                       callback=sd_callback):
                    start_t = time.time()
                    while True:
                        try:
                            data = audio_q.get(timeout=5)
                        except queue.Empty:
                            if time.time() - start_t > 15:
                                print("⏱️ Listening timed out")
                                return ""
                            continue
                        if rec.AcceptWaveform(data):
                            try:
                                result = json.loads(rec.Result())
                                return result.get("text", "")
                            except Exception:
                                return ""
        # Fallback: Google Speech API
        r = sr.Recognizer()
        print("🎤 Recording Japanese (5s)...")
        audio_bytes = record_audio(duration=5, samplerate=16000)
        audio_data = sr.AudioData(audio_bytes, 16000, 2)
        try:
            return r.recognize_google(audio_data, language="ja-JP")
        except sr.RequestError as e:
            print("❗ Google Speech API request failed:", e)
            return ""
        except sr.UnknownValueError:
            print("❗ Google Speech could not understand audio")
            return ""

    # Other languages via Vosk
    model_path = language_models.get(src_lang)
    if not model_path or not os.path.isdir(model_path):
        print(f"❗ Vosk model for '{src_lang}' not found. Expected folder: '{model_path}'")
        return ""
    try:
        model = vosk.Model(model_path)
    except Exception as e:
        print("❗ Failed to load Vosk model:", e)
        return ""
    rec = vosk.KaldiRecognizer(model, 16000)
    try:
        while True:
            audio_q.get_nowait()
    except queue.Empty:
        pass
    with sd.RawInputStream(samplerate=16000, blocksize=8000,
                           dtype="int16", channels=1,
                           callback=sd_callback):
        print("🎤 Speak now (listening)...")
        start_t = time.time()
        while True:
            try:
                data = audio_q.get(timeout=5)
            except queue.Empty:
                if time.time() - start_t > 15:
                    print("⏱️ Listening timed out")
                    return ""
                continue
            if rec.AcceptWaveform(data):
                try:
                    result = json.loads(rec.Result())
                    return result.get("text", "")
                except Exception:
                    return ""

# -----------------------------
# Translation
def translate_text(text, src_lang, target_lang):
    return GoogleTranslator(source=src_lang, target=target_lang).translate(text)

# -----------------------------
# Speech Output
def speak(text, lang="en"):
    print(f"speak(): requested lang={lang!r}, text={text!r}")
    if (lang or 'en').lower() != 'en':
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
            print("❗ gTTS path failed:", e)
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        return
    except Exception as e:
        print("⚠️ pyttsx3 failed:", e)

# -----------------------------
# Main Loop
while True:
    print("\n🔄 Choose mode:")
    print("1. Text to Text")
    print("2. Voice to Text")
    print("3. Voice to Voice")
    print("4. Text to Voice")
    print("0. Exit")
    mode = input("Enter choice (0-4): ").strip()

    if mode == "0":
        break

    print("\n🌐 Languages: en (English), hi (Hindi), fr (French), ar (Arabic), ja (Japanese), ta (Tamil)")
    src_lang = input("Enter source language code: ").strip()
    target_lang = input("Enter target language code: ").strip()

    translated = None
    text = None

    if mode == "1":
        text = input("📝 Enter text: ")
        translated = translate_text(text, src_lang, target_lang)
        print("✅ Translated:", translated)

    elif mode == "2":
        text = recognize_voice(src_lang)
        print("📝 Recognized:", text)
        translated = translate_text(text, src_lang, target_lang)
        print("✅ Translated:", translated)
        if translated and translated.strip():
            next_action = input("\n🔄 What next?\n1. Speak translation\n2. Return to menu\n3. Exit\nEnter choice: ").strip()
            if next_action == "1":
                print("🔊 Speaking output...")
                speak(translated, target_lang)
                print("🔊 Finished speaking output")
            elif next_action == "3":
                break

    elif mode == "3":
        text = recognize_voice(src_lang)
        print("📝 Recognized:", text)
        translated = translate_text(text, src_lang, target_lang)
        print("✅ Translated:", translated)
        print("🔊 Speaking output...")
        speak(translated, target_lang)
        print("🔊 Finished speaking output")

    elif mode == "4":
        text = input("📝 Enter text to translate and speak: ")
        print("📝 Original:", text)
        translated = translate_text(text, src_lang, target_lang)
        print("✅ Translated:", translated)
        print("🔊 Speaking translated output...")
        speak(translated, target_lang)
        print("🔊 Finished speaking translated output")
