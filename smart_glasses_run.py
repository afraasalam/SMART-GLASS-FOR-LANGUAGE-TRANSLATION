"""smart_glasses_run.py

Integrated prototype: transcribe (file or mic) -> translate -> display -> optional TTS

Usage examples:
  python smart_glasses_run.py file --model <vosk-model-dir> --audio <wav>
  python smart_glasses_run.py mic --model <vosk-model-dir>

Notes:
- Requires `vosk` for ASR (already installed in this session).
- For translation, `transformers`, `sentencepiece` and `torch` are required. The script
  will attempt to load the MarianMT model; the first run downloads weights from Hugging Face.
"""
import argparse
import sys
import json
import threading

# Ensure stdout can print Unicode (Hindi/Tamil/etc.) in Windows consoles
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    # Older Pythons or unusual streams may not support reconfigure; ignore
    pass


class Translator:
    def __init__(self, model_name: str, device: str = None):
        self.model_name = model_name
        self.device = device
        self.model = None
        self.tokenizer = None

    def load(self):
        if self.model is not None:
            return
        try:
            from transformers import MarianMTModel, MarianTokenizer
            import torch
        except Exception as e:
            raise RuntimeError(f"Translation dependencies missing: {e}")
        print(f"Loading translator {self.model_name} on device {self.device}")
        self.tokenizer = MarianTokenizer.from_pretrained(self.model_name)
        self.model = MarianMTModel.from_pretrained(self.model_name)
        if self.device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.device)

    def translate(self, text: str) -> str:
        if not text:
            return ""
        self.load()
        import torch
        batch = self.tokenizer([text], return_tensors="pt", truncation=True, padding=True)
        for k, v in batch.items():
            batch[k] = v.to(self.device)
        with torch.no_grad():
            generated = self.model.generate(**batch, max_length=256)
        out = self.tokenizer.batch_decode(generated, skip_special_tokens=True)
        return out[0]


def tts_speak(text: str):
    try:
        import pyttsx3
    except Exception:
        print("pyttsx3 not available; skipping TTS.")
        return
    engine = pyttsx3.init()
    engine.setProperty('rate', 150)
    engine.say(text)
    engine.runAndWait()


def transcribe_file(vosk_model: str, audio_path: str) -> str:
    try:
        import wave
        import vosk
    except Exception as e:
        raise RuntimeError(f"ASR dependencies missing: {e}")

    wf = wave.open(audio_path, 'rb')
    if wf.getnchannels() != 1 or wf.getsampwidth() != 2:
        raise RuntimeError('Audio must be mono 16-bit PCM WAV')
    model = vosk.Model(vosk_model)
    rec = vosk.KaldiRecognizer(model, wf.getframerate())
    results = []
    while True:
        data = wf.readframes(4000)
        if len(data) == 0:
            break
        if rec.AcceptWaveform(data):
            res = json.loads(rec.Result())
            if res.get('text'):
                results.append(res.get('text'))
    final = json.loads(rec.FinalResult())
    if final.get('text'):
        results.append(final.get('text'))
    return ' '.join(results).strip()


def main():
    parser = argparse.ArgumentParser(description='Smart Glasses translate runner')
    sub = parser.add_subparsers(dest='mode')

    p_file = sub.add_parser('file')
    p_file.add_argument('--model', required=True, help='Vosk model directory')
    p_file.add_argument('--audio', required=True, help='Path to WAV audio (mono 16-bit PCM)')
    p_file.add_argument('--tgt', default='hi', help='Target language code for translation (default: hi)')
    p_file.add_argument('--no-tts', action='store_true', help='Disable TTS')

    args = parser.parse_args()

    if args.mode == 'file':
        print('Running file transcription...')
        try:
            src_text = transcribe_file(args.model, args.audio)
        except Exception as e:
            print('Error during transcription:', e)
            sys.exit(1)
        print('[ASR] ', src_text)
        # build model name for MarianMT
        model_name = f"Helsinki-NLP/opus-mt-en-{args.tgt}"
        translator = Translator(model_name)
        try:
            translated = translator.translate(src_text)
            print('[Translation] ', translated)
            if not args.no_tts:
                t = threading.Thread(target=tts_speak, args=(translated,))
                t.start()
        except Exception as e:
            print('Translation failed (missing deps or model):', e)
            print('You can install transformers/sentencepiece/torch and rerun.')
            sys.exit(2)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
