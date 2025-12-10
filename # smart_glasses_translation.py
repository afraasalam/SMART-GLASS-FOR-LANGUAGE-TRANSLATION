import os, json, queue, tempfile, time
import vosk, sounddevice as sd
import numpy as np
from deep_translator import GoogleTranslator
import pyttsx3
from gtts import gTTS
import threading
import speech_recognition as sr

# -----------------------------
# Installed Vosk models
language_models = {
    "en": "vosk-model-small-en-us-0.15",
    "hi": "vosk-model-small-hi-0.22",
    "fr": "vosk-model-fr-0.22",
    "ar": "vosk-model-ar-0.22-linto-1.1.0"
    # Tamil handled separately via Google Speech API
}

audio_q = queue.Queue()
def sd_callback(indata, frames, t, status):
    if status:
        print("⚠️", status)
    # ensure we push raw bytes (use tobytes on numpy array)
    try:
        audio_q.put(indata.tobytes())
    except Exception:
        # fallback: try converting directly
        audio_q.put(bytes(indata))


def record_audio(duration=5, samplerate=16000):
    """Record `duration` seconds from the default input using sounddevice and return raw int16 bytes."""
    num_frames = int(duration * samplerate)
    data = sd.rec(frames=num_frames, samplerate=samplerate, channels=1, dtype='int16')
    sd.wait()
    # ensure contiguous int16 bytes
    if isinstance(data, np.ndarray):
        return data.tobytes()
    return bytes(data)

# -----------------------------
# Recognition
def recognize_voice(src_lang):
    if src_lang == "ta":  # Tamil via Google Speech API (record via sounddevice to avoid PyAudio)
        # Prefer a local Vosk Tamil model if configured
        model_path = language_models.get('ta')
        if model_path and os.path.isdir(model_path):
            # reuse the Vosk path for Tamil if a model is available
            try:
                model = vosk.Model(model_path)
                rec = vosk.KaldiRecognizer(model, 16000)
            except Exception as e:
                print("❗ Failed to load Vosk Tamil model:", e)
                # fall through to Google path
            else:
                print("🎤 Speak now (Tamil, using Vosk)...")
                # clear queue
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
                                print("⏱️  Listening timed out")
                                return ""
                            continue

                        if rec.AcceptWaveform(data):
                            try:
                                result = json.loads(rec.Result())
                                return result.get("text", "")
                            except Exception:
                                return ""

        # No local model — record via sounddevice and send to Google recognizer
        r = sr.Recognizer()
        print("🎤 Recording Tamil (5s)...")
        try:
            audio_bytes = record_audio(duration=5, samplerate=16000)
        except Exception as e:
            print("❗ Failed to record audio:", e)
            return ""

        try:
            audio_data = sr.AudioData(audio_bytes, 16000, 2)
            return r.recognize_google(audio_data, language="ta-IN")
        except sr.RequestError as e:
            print("❗ Google Speech API request failed:", e)
            return ""
        except sr.UnknownValueError:
            print("❗ Google Speech could not understand audio")
            return ""
    else:  # Other languages via Vosk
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

        # clear any leftover audio in queue
        try:
            while True:
                audio_q.get_nowait()
        except queue.Empty:
            pass

        with sd.RawInputStream(samplerate=16000, blocksize=8000,
                               dtype="int16", channels=1,
                               callback=sd_callback):
            print("🎤 Speak now (listening, say something)...")
            start_t = time.time()
            # wait for recognizer to return a final result or timeout
            while True:
                try:
                    data = audio_q.get(timeout=5)
                except queue.Empty:
                    # timeout: give up after some time
                    if time.time() - start_t > 15:
                        print("⏱️  Listening timed out")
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

    # If the requested language is not English, prefer gTTS+playsound to guarantee
    # language-appropriate audio (pyttsx3 often has only system-default voices).
    if (lang or 'en').lower() != 'en':
        try:
            tts = gTTS(text=text, lang=lang)
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
            tmp.close()
            tts.save(tmp.name)
            print(f"speak(): gTTS saved mp3 at: {tmp.name}")

            try:
                from playsound import playsound
                print("speak(): playing mp3 with playsound")
                playsound(tmp.name)
                print("speak(): playsound playback finished")
            except Exception as e:
                print("speak(): playsound failed, trying OS opener:", e)
                try:
                    if os.name == 'nt':
                        os.startfile(tmp.name)
                        print("speak(): opened mp3 with os.startfile (async)")
                    else:
                        import subprocess, shutil
                        opener = None
                        for cmd in ("xdg-open", "open", "gio", "kde-open"):
                            if shutil.which(cmd):
                                opener = cmd
                                break
                        if opener:
                            subprocess.Popen([opener, tmp.name])
                            print(f"speak(): opened mp3 with {opener} (async)")
                        else:
                            print("⚠️ No known opener to play MP3 on this system. File saved at:", tmp.name)
                except Exception as e2:
                    print("⚠️ Failed to play MP3 with playsound or os default opener:", e, e2)

            try:
                os.remove(tmp.name)
                print(f"speak(): removed temp mp3 {tmp.name}")
            except Exception:
                print(f"speak(): could not remove temp mp3 {tmp.name}")
            return
        except Exception as e:
            print("❗ gTTS path failed:", e)

    # Otherwise attempt pyttsx3 for English (or fallback to it)
    try:
        engine = pyttsx3.init()
        selected_voice = None
        try:
            voices = engine.getProperty('voices')
            lang_lower = (lang or 'en').lower()
            for v in voices:
                try:
                    langs = str(getattr(v, 'languages', '')).lower()
                    name = str(getattr(v, 'name', '')).lower()
                    if lang_lower in langs or lang_lower in name:
                        selected_voice = v.id
                        break
                except Exception:
                    continue
        except Exception:
            selected_voice = None

        if selected_voice:
            print(f"speak(): selecting pyttsx3 voice id={selected_voice}")
            engine.setProperty('voice', selected_voice)
        else:
            print("speak(): no matching pyttsx3 voice found; using default voice")

        engine.say(text)
        engine.runAndWait()
        print("speak(): pyttsx3 playback finished")
        return
    except Exception as e:
        print("⚠️ pyttsx3 failed:", e)

    # Fallback: use gTTS to create an MP3 then play it synchronously via playsound
    try:
        tts = gTTS(text=text, lang=lang)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp.close()
        tts.save(tmp.name)
        print(f"speak(): gTTS saved mp3 at: {tmp.name}")

        try:
            # import playsound lazily to avoid hard dependency when pyttsx3 works
            from playsound import playsound
            print("speak(): playing mp3 with playsound")
            playsound(tmp.name)
            print("speak(): playsound playback finished")
        except Exception as e:
            print("speak(): playsound failed, trying OS opener:", e)
            # fallback: try os.startfile on Windows (may be asynchronous)
            try:
                if os.name == 'nt':
                    os.startfile(tmp.name)
                    print("speak(): opened mp3 with os.startfile (async)")
                else:
                    import subprocess, shutil
                    opener = None
                    for cmd in ("xdg-open", "open", "gio", "kde-open"):
                        if shutil.which(cmd):
                            opener = cmd
                            break
                    if opener:
                        subprocess.Popen([opener, tmp.name])
                        print(f"speak(): opened mp3 with {opener} (async)")
                    else:
                        print("⚠️ No known opener to play MP3 on this system. File saved at:", tmp.name)
            except Exception as e2:
                print("⚠️ Failed to play MP3 with playsound or os default opener:", e, e2)

        # remove temp file
        try:
            os.remove(tmp.name)
            print(f"speak(): removed temp mp3 {tmp.name}")
        except Exception:
            print(f"speak(): could not remove temp mp3 {tmp.name}")
        return
    except Exception as e:
        print("❗ Failed to synthesize speech:", e)

# -----------------------------
# Main Loop
while True:
    print("\n🔄 Choose mode:")
    print("1. Text to Text")
    print("2. Voice to Text")
    print("3. Voice to Voice")
    print("0. Exit")
    
    mode = input("Enter choice (0-3): ")

    if mode == "0": break

    print("\n🌐 Languages: en (English), hi (Hindi), fr (French), ar (Arabic), ta (Tamil)")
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
        
        # After Voice to Text, offer option to speak the translation
        if translated and translated.strip():
            next_action = input("\n🔄 What next?\n1. Speak translation\n2. Do another task\n3. Exit\nEnter choice: ").strip()
            if next_action == "1":
                print("🔊 Speaking output...")
                try:
                    speak(translated, target_lang)
                    print("🔊 Finished speaking output")
                except Exception as e:
                    print("❗ Error during speak():", e)

    elif mode == "3":
        text = recognize_voice(src_lang)
        print("📝 Recognized:", text)
        translated = translate_text(text, src_lang, target_lang)
        print("✅ Translated:", translated)
        print("🔊 Speaking output...")
        try:
            speak(translated, target_lang)
            print("🔊 Finished speaking output")
        except Exception as e:
            print("❗ Error during speak():", e)
    
    elif mode == "4":
        # Text -> Translated Voice: translate entered text then speak in target language
        text = input("📝 Enter text to translate and speak: ")
        print("📝 Original:", text)
        translated = translate_text(text, src_lang, target_lang)
        print("✅ Translated:", translated)
        print("🔊 Speaking translated output...")
        try:
            speak(translated, target_lang)
            print("🔊 Finished speaking translated output")
        except Exception as e:
            print("❗ Error during speak():", e)
