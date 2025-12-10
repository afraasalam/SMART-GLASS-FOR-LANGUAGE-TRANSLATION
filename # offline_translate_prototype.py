# offline_translate_prototype.py
import queue
import sounddevice as sd
import json
import pyttsx3
from vosk import Model, KaldiRecognizer
from transformers import MarianMTModel, MarianTokenizer

# ---------- CONFIG ----------
VOSK_MODEL_PATH = "model"        # folder containing vosk model
SRC_LANG = "en"                  # source language
MT_MODEL_NAME = "Helsinki-NLP/opus-mt-en-fr"  # example: English → French
SAMPLE_RATE = 16000
DEVICE = None  # microphone (None = default)
# ----------------------------

# Load models
print("Loading models… this may take a minute")
model = Model(VOSK_MODEL_PATH)
rec = KaldiRecognizer(model, SAMPLE_RATE)
rec.SetWords(True)
tokenizer = MarianTokenizer.from_pretrained(MT_MODEL_NAME)
mt_model = MarianMTModel.from_pretrained(MT_MODEL_NAME)
tts = pyttsx3.init()
tts.setProperty('rate', 150)
q = queue.Queue()

def audio_callback(indata, frames, time_info, status):
    if status:
        print(status)
    q.put(bytes(indata))

def translate_and_speak(text):
    batch = tokenizer.prepare_seq2seq_batch([text], return_tensors="pt")
    gen = mt_model.generate(**batch)
    translated = tokenizer.decode(gen[0], skip_special_tokens=True)
    print(f"→ {translated}")
    tts.say(translated)
    tts.runAndWait()

def listen_loop():
    print("Listening…  (Ctrl + C to stop)")
    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=8000,
                           dtype='int16', channels=1,
                           callback=audio_callback, device=DEVICE):
        while True:
            data = q.get()
            if rec.AcceptWaveform(data):
                res = json.loads(rec.Result())
                text = res.get("text", "")
                if text:
                    print("You said:", text)
                    translate_and_speak(text)

if __name__ == "__main__":
    try:
        listen_loop()
    except KeyboardInterrupt:
        print("\nStopped.")
