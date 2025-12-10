"""smart_glasses_full.py

Integrated prototype: transcribe (file or mic) -> translate -> display -> optional TTS

Usage examples:
  python smart_glasses_full.py file --model <vosk-model-dir> --audio <wav>
  python smart_glasses_full.py mic --model <vosk-model-dir>
"""
import argparse
import sys
import json
import threading

# ensure unicode output
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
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
        from transformers import MarianMTModel, MarianTokenizer
        import torch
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
        print('pyttsx3 not available; skipping TTS')
        return
    engine = pyttsx3.init()
    engine.setProperty('rate', 150)
    engine.say(text)
    engine.runAndWait()


def transcribe_file(vosk_model: str, audio_path: str) -> str:
    import wave
    import vosk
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


def run_file_mode(model_path, audio_path, tgt='hi', model_name=None, no_tts=False):
    src = transcribe_file(model_path, audio_path)
    print('[ASR]', src)
    model_id = model_name or f'Helsinki-NLP/opus-mt-en-{tgt}'
    trans = Translator(model_id)
    try:
        out = trans.translate(src)
        print('[Translation]', out)
        if not no_tts:
            threading.Thread(target=tts_speak, args=(out,)).start()
    except Exception as e:
        print('Translation failed:', e)


def run_mic_mode(model_path, samplerate=16000, device=None, tgt='hi', model_name=None, no_tts=False):
    import sounddevice as sd
    import queue
    import vosk
    from gui_subtitle import SubtitleWindow

    q = queue.Queue()

    def audio_callback(indata, frames, time_info, status):
        if status:
            print('Audio status:', status)
        q.put(bytes(indata))

    model = vosk.Model(model_path)
    rec = vosk.KaldiRecognizer(model, samplerate)
    rec.SetWords(True)

    model_id = model_name or f'Helsinki-NLP/opus-mt-en-{tgt}'
    translator = Translator(model_id)

    # try create GUI
    gui = None
    try:
        gui = SubtitleWindow()
    except Exception:
        gui = None

    print('Starting mic. Ctrl+C to stop.')
    with sd.RawInputStream(samplerate=samplerate, blocksize=8000, dtype='int16', channels=1, callback=audio_callback, device=device):
        partial = ''
        while True:
            data = q.get()
            if rec.AcceptWaveform(data):
                res = json.loads(rec.Result())
                text = res.get('text','').strip()
                if text:
                    print('[ASR]', text)
                    try:
                        out = translator.translate(text)
                    except Exception as e:
                        print('Translation failed:', e)
                        out = ''
                    print('[Translation]', out)
                    if gui:
                        gui.show(out)
                    if not no_tts:
                        threading.Thread(target=tts_speak, args=(out,)).start()
            else:
                pr = json.loads(rec.PartialResult())
                part = pr.get('partial','').strip()
                if part and part != partial:
                    partial = part
                    print('[ASR partial]', partial, end='\r')


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='mode')
    pf = sub.add_parser('file')
    pf.add_argument('--model', required=True)
    pf.add_argument('--audio', required=True)
    pf.add_argument('--tgt', default='hi')
    pf.add_argument('--model-name', default=None)
    pf.add_argument('--no-tts', action='store_true')

    pm = sub.add_parser('mic')
    pm.add_argument('--model', required=True)
    pm.add_argument('--samplerate', type=int, default=16000)
    pm.add_argument('--device', type=int, default=None)
    pm.add_argument('--tgt', default='hi')
    pm.add_argument('--model-name', default=None)
    pm.add_argument('--no-tts', action='store_true')

    args = parser.parse_args()
    if args.mode == 'file':
        run_file_mode(args.model, args.audio, tgt=args.tgt, model_name=args.model_name, no_tts=args.no_tts)
    elif args.mode == 'mic':
        run_mic_mode(args.model, samplerate=args.samplerate, device=args.device, tgt=args.tgt, model_name=args.model_name, no_tts=args.no_tts)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
