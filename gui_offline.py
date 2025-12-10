import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import sounddevice as sd
import tempfile, os, time, json
import pyttsx3
import vosk
try:
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
except ImportError:
    AutoTokenizer = None

SAMPLE_RATE = 16000
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), 'output')
os.makedirs(OUTPUT_DIR, exist_ok=True)
VOSK_MODEL_PATH = os.path.join(os.path.dirname(__file__), 'vosk-model-small-en-us-0.15')

# offline translation cache
_translators = {}

def get_translator(src, tgt):
    if AutoTokenizer is None:
        return None
    key = f"{src}-{tgt}"
    if key not in _translators:
        try:
            model_name = f"Helsinki-NLP/opus-mt-{src}-{tgt}"
            tok = AutoTokenizer.from_pretrained(model_name)
            mod = AutoModelForSeq2SeqLM.from_pretrained(model_name)
            _translators[key] = (tok, mod)
        except Exception:
            return None
    return _translators.get(key)

def translate_text(text, src, tgt):
    if not text:
        return ""
    try:
        pair = get_translator(src, tgt)
        if not pair:
            return f"[Model not found for {src}-{tgt}]"
        tok, mod = pair
        inputs = tok.encode(text, return_tensors="pt")
        outputs = mod.generate(inputs, max_length=128)
        result = tok.decode(outputs[0], skip_special_tokens=True)
        return result
    except Exception as e:
        return f"[Translate error: {e}]"

def record_audio_bytes(duration=5):
    frames = int(duration * SAMPLE_RATE)
    data = sd.rec(frames=frames, samplerate=SAMPLE_RATE, channels=1, dtype='int16')
    sd.wait()
    return data.tobytes()

def recognize_bytes_with_vosk(audio_bytes):
    if not os.path.isdir(VOSK_MODEL_PATH):
        return f"[Vosk model not found at {VOSK_MODEL_PATH}]"
    try:
        model = vosk.Model(VOSK_MODEL_PATH)
        rec = vosk.KaldiRecognizer(model, SAMPLE_RATE)
        rec.AcceptWaveform(audio_bytes)
        result = json.loads(rec.Result())
        return result.get('text', '')
    except Exception as e:
        return f"[Vosk error: {e}]"

def synthesize_to_wav(text, lang='en'):
    if not text:
        return None
    try:
        ts = int(time.time() * 1000)
        fname = f"tts_{lang}_{ts}.wav"
        path = os.path.join(OUTPUT_DIR, fname)
        engine = pyttsx3.init()
        try:
            voices = engine.getProperty('voices')
            for v in voices:
                langs = str(getattr(v, 'languages', '')).lower()
                if lang.lower() in langs or lang[:2].lower() in langs:
                    engine.setProperty('voice', v.id)
                    break
        except Exception:
            pass
        engine.save_to_file(text, path)
        engine.runAndWait()
        return path if os.path.exists(path) else None
    except Exception:
        return None

def play_file(path):
    try:
        if os.name == 'nt':
            os.startfile(path)
        return True
    except Exception:
        return False

class OfflineGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Smart Glass - Language Translation offline mode')
        self.geometry('700x500')
        self.selected_mode = None
        
        # Styles
        style = ttk.Style(self)
        style.configure('Large.TButton', font=('Segoe UI', 11), padding=8)
        
        # Status bar
        sb = ttk.Frame(self)
        sb.pack(fill='x', side='bottom')
        self.status_lbl = ttk.Label(sb, text='Ready')
        self.status_lbl.pack(side='left', padx=6)
        self.progress = ttk.Progressbar(sb, mode='indeterminate', length=200)
        self.progress.pack(side='right', padx=6)
        
        # Main container
        self.container = ttk.Frame(self)
        self.container.pack(fill='both', expand=True)
        
        self.frames = {}
        for F in (SplashPage, OptionsPage, StagePage):
            frame = F(parent=self.container, controller=self)
            self.frames[F] = frame
            frame.grid(row=0, column=0, sticky='nsew')
        
        self.show_frame(SplashPage)
        self.bind('<Key>', self._on_key)
    
    def show_frame(self, cls):
        frame = self.frames[cls]
        frame.tkraise()
    
    def set_status(self, text):
        try:
            self.status_lbl.config(text=text)
        except:
            pass
    
    def start_progress(self):
        try:
            self.progress.start(10)
        except:
            pass
    
    def stop_progress(self):
        try:
            self.progress.stop()
        except:
            pass
    
    def _on_key(self, event):
        if event.keysym in ('1','2','3'):
            if isinstance(self.frames.get(OptionsPage), ttk.Frame):
                modes = {'1':'text', '2':'v2t', '3':'v2v'}
                self.selected_mode = modes.get(event.keysym)
                self.show_frame(StagePage)
        elif event.keysym == 'Escape':
            self.show_frame(OptionsPage)

class SplashPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        # Create a centered frame for all content
        center_frame = ttk.Frame(self)
        center_frame.pack(expand=True, fill='both')
        ttk.Label(center_frame, text='                SMART GLASS FOR\n               LANGUAGE TRANSLATION', font=('Segoe UI', 24, 'bold'), justify='center').pack(pady=20, expand=True)
        ttk.Label(center_frame, text='               Vosk + MarianMT + pyttsx3\n                   (Fully Offline)', font=('Segoe UI', 10)).pack(pady=10)
        ttk.Button(center_frame, text='Start', style='Large.TButton', command=lambda: controller.show_frame(OptionsPage)).pack(pady=20)

class OptionsPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        ttk.Label(self, text='Choose Mode', font=('Segoe UI', 18)).pack(pady=20)
        ttk.Button(self, text='1. Text → Text', width=30, style='Large.TButton', command=lambda: self._choose('text')).pack(pady=8)
        ttk.Button(self, text='2. Voice → Text (LECTURE CAPTURING)', width=30, style='Large.TButton', command=lambda: self._choose('v2t')).pack(pady=8)
        ttk.Button(self, text='3. Voice → Voice (LIVE INTERACTION)', width=30, style='Large.TButton', command=lambda: self._choose('v2v')).pack(pady=8)
        ttk.Button(self, text='Back', command=lambda: controller.show_frame(SplashPage)).pack(pady=20)
    
    def _choose(self, mode):
        self.controller.selected_mode = mode
        self.controller.show_frame(StagePage)

class StagePage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        top = ttk.Frame(self)
        top.pack(fill='x', pady=8)
        ttk.Button(top, text='Back', command=lambda: controller.show_frame(OptionsPage)).pack(side='left', padx=8)
        self.title_lbl = ttk.Label(top, text='', font=('Segoe UI', 14))
        self.title_lbl.pack(side='left', padx=10)
        
        self.body = ttk.Frame(self)
        self.body.pack(fill='both', expand=True, padx=8, pady=8)
    
    def tkraise(self, aboveThis=None):
        mode = getattr(self.controller, 'selected_mode', None)
        if mode == 'text':
            self.title_lbl.config(text='Text → Text')
        elif mode == 'v2t':
            self.title_lbl.config(text='Voice → Text')
        elif mode == 'v2v':
            self.title_lbl.config(text='Voice → Voice')
        self.show_controls()
        super().tkraise(aboveThis)
    
    def clear_body(self):
        for w in self.body.winfo_children():
            w.destroy()
    
    def show_controls(self):
        self.clear_body()
        mode = getattr(self.controller, 'selected_mode', None)
        
        if mode == 'text':
            # Use a grid content frame to ensure consistent vertical layout
            content = ttk.Frame(self.body)
            content.pack(fill='both', expand=True, pady=4)
            content.columnconfigure(0, weight=1)
            frm = ttk.Frame(content)
            frm.grid(row=2, column=0, pady=8)
            ttk.Label(frm, text='Source:').grid(row=0, column=0, padx=6)
            src_cb = ttk.Combobox(frm, values=['en','hi','ta','fr','ar'], width=6)
            src_cb.set('en'); src_cb.grid(row=0, column=1, padx=6)
            ttk.Label(frm, text='Target:').grid(row=0, column=2, padx=6)
            tgt_cb = ttk.Combobox(frm, values=['hi','ta','fr','ar','en'], width=6)
            tgt_cb.set('hi'); tgt_cb.grid(row=0, column=3, padx=6)

            ttk.Label(content, text='Enter text to translate:').grid(row=0, column=0, sticky='w', padx=4, pady=(4,2))
            input_txt = scrolledtext.ScrolledText(content, width=70, height=6)
            input_txt.grid(row=1, column=0, sticky='nsew', padx=4)


           
            output_txt = scrolledtext.ScrolledText(content, width=70, height=6)
            output_txt.grid(row=3, column=0, sticky='nsew', padx=4, pady=(6,2))

            def do_translate():
                txt = input_txt.get('1.0','end').strip()
                if not txt:
                    return
                self.controller.set_status('Translating...')
                self.controller.start_progress()
                def _t():
                    res = translate_text(txt, src_cb.get(), tgt_cb.get())
                    output_txt.delete('1.0','end')
                    output_txt.insert('1.0', res)
                    self.controller.set_status('Synthesizing...')
                    path = synthesize_to_wav(res, tgt_cb.get())
                    if path:
                        output_txt.insert('end', f"\n\n[Audio: {path}]\n")
                        self.controller.set_status('Playing...')
                        play_file(path)
                    self.controller.stop_progress()
                    self.controller.set_status('Ready')
                threading.Thread(target=_t, daemon=True).start()

            # Center the action button
            btn_frm = ttk.Frame(content)
            btn_frm.grid(row=4, column=0, pady=10)
            ttk.Button(btn_frm, text='Translate & Speak', style='Large.TButton', command=do_translate).pack()
        
        elif mode == 'v2t':
            # Voice -> Text: grid layout with centered record button
            content = ttk.Frame(self.body)
            content.pack(fill='both', expand=True, pady=4)
            content.columnconfigure(0, weight=1)

            ttk.Label(content, text='Press Record to capture 5s and recognize:').grid(row=0, column=0, sticky='w', padx=4, pady=(4,6))
            out = scrolledtext.ScrolledText(content, width=70, height=10)
            out.grid(row=1, column=0, sticky='nsew', padx=4)

            def do_record():
                def _r():
                    self.controller.set_status('Recording...')
                    self.controller.start_progress()
                    aud = record_audio_bytes(duration=5)
                    self.controller.set_status('Recognizing...')
                    text = recognize_bytes_with_vosk(aud)
                    out.delete('1.0','end')
                    out.insert('1.0', text)
                    self.controller.stop_progress()
                    self.controller.set_status('Ready')
                threading.Thread(target=_r, daemon=True).start()

            btn_frm = ttk.Frame(content)
            btn_frm.grid(row=2, column=0, pady=10)
            ttk.Button(btn_frm, text='Record 5s', style='Large.TButton', command=do_record).pack()
        
        elif mode == 'v2v':
            # Voice -> Voice: grid layout with target selector and centered action button
            content = ttk.Frame(self.body)
            content.pack(fill='both', expand=True, pady=4)
            content.columnconfigure(0, weight=1)

            ttk.Label(content, text='Record 5s, translate and speak:').grid(row=0, column=0, sticky='w', padx=4, pady=(4,6))
            frm = ttk.Frame(content)
            frm.grid(row=1, column=0, pady=4)
            ttk.Label(frm, text='Target:').grid(row=0, column=0, padx=6)
            tgt_cb = ttk.Combobox(frm, values=['hi','ta','fr','ar','en'], width=6)
            tgt_cb.set('hi'); tgt_cb.grid(row=0, column=1, padx=6)

            out = scrolledtext.ScrolledText(content, width=70, height=10)
            out.grid(row=2, column=0, sticky='nsew', padx=4)

            def do_rv():
                def _rv():
                    self.controller.set_status('Recording...')
                    self.controller.start_progress()
                    aud = record_audio_bytes(duration=5)
                    self.controller.set_status('Recognizing...')
                    text = recognize_bytes_with_vosk(aud)
                    if not text or '[' in text:
                        out.insert('1.0','[No speech recognized]')
                        self.controller.stop_progress()
                        self.controller.set_status('Ready')
                        return
                    self.controller.set_status('Translating...')
                    tr = translate_text(text, 'en', tgt_cb.get())
                    out.delete('1.0','end')
                    out.insert('1.0', tr)
                    self.controller.set_status('Synthesizing...')
                    path = synthesize_to_wav(tr, tgt_cb.get())
                    if path:
                        out.insert('end', f"\n\n[Audio: {path}]\n")
                        self.controller.set_status('Playing...')
                        play_file(path)
                    self.controller.stop_progress()
                    self.controller.set_status('Ready')
                threading.Thread(target=_rv, daemon=True).start()

            btn_frm = ttk.Frame(content)
            btn_frm.grid(row=3, column=0, pady=10)
            ttk.Button(btn_frm, text='Record & Translate', style='Large.TButton', command=do_rv).pack()

if __name__ == '__main__':
    app = OfflineGUI()
    app.mainloop()
