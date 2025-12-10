import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import sounddevice as sd
import numpy as np
import tempfile, os, time
import speech_recognition as sr
from deep_translator import GoogleTranslator
from gtts import gTTS
from playsound import playsound


SAMPLE_RATE = 16000


def record_audio_bytes(duration=5, samplerate=SAMPLE_RATE):
    frames = int(duration * samplerate)
    data = sd.rec(frames=frames, samplerate=samplerate, channels=1, dtype='int16')
    sd.wait()
    return data.tobytes()


def recognize_bytes_with_google(audio_bytes, samplerate=SAMPLE_RATE, lang='en-US'):
    r = sr.Recognizer()
    try:
        audio_data = sr.AudioData(audio_bytes, samplerate, 2)
        return r.recognize_google(audio_data, language=lang)
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as e:
        return f"[Speech API error: {e}]"


def translate_text(text, src, tgt):
    if not text:
        return ""
    try:
        # deep_translator expects src/tgt codes like 'en','hi'
        return GoogleTranslator(source=src, target=tgt).translate(text)
    except Exception as e:
        return f"[Translate error: {e}]"


OUTPUT_DIR = os.path.join(os.path.dirname(__file__), 'output')
os.makedirs(OUTPUT_DIR, exist_ok=True)


def synthesize_gtts_to_file(text, lang='en'):
    """Synthesize speech to an MP3 file in the output directory and return its path."""
    if not text:
        return None
    try:
        ts = int(time.time() * 1000)
        fname = f"tts_{lang}_{ts}.mp3"
        path = os.path.join(OUTPUT_DIR, fname)
        tts = gTTS(text=text, lang=lang)
        tts.save(path)
        return path
    except Exception as e:
        return None


def play_file(path):
    try:
        playsound(path)
        return True
    except Exception:
        return False


class SmartGlassGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Smart Glass - Language Translation')
        self.geometry('640x420')
        self.resizable(False, False)
        self.selected_mode = None

        self.container = ttk.Frame(self)
        self.container.pack(fill='both', expand=True)
        # status bar and progress
        self.status_bar = ttk.Frame(self)
        self.status_bar.pack(fill='x', side='bottom')
        self.status_label = ttk.Label(self.status_bar, text='Ready')
        self.status_label.pack(side='left', padx=6)
        self.progress = ttk.Progressbar(self.status_bar, mode='indeterminate', length=200)
        self.progress.pack(side='right', padx=6)
        # Styles
        style = ttk.Style(self)
        try:
            style.configure('Large.TButton', font=('Segoe UI', 11), padding=8)
        except Exception:
            pass

        # Keyboard shortcuts
        self.bind('<Key>', self._on_key)

        self.frames = {}
        for F in (SplashPage, OptionsPage, StageTwoPage, TextPage, VoiceToTextPage, VoiceToVoicePage):
            frame = F(parent=self.container, controller=self)
            self.frames[F] = frame
            frame.grid(row=0, column=0, sticky='nsew')

        self.show_frame(SplashPage)

    def show_frame(self, cls):
        # simple fade transition between frames (adjusts window alpha)
        try:
            for a in (1.0, 0.8, 0.6, 0.4, 0.2, 0.0):
                self.attributes('-alpha', a)
                self.update()
                time.sleep(0.02)
        except Exception:
            pass
        frame = self.frames[cls]
        frame.tkraise()
        try:
            for a in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
                self.attributes('-alpha', a)
                self.update()
                time.sleep(0.02)
        except Exception:
            pass

    def set_status(self, text: str):
        try:
            self.status_label.config(text=text)
        except Exception:
            pass

    def start_progress(self):
        try:
            self.progress.start(10)
        except Exception:
            pass

    def stop_progress(self):
        try:
            self.progress.stop()
        except Exception:
            pass

    def _on_key(self, event):
        # numeric shortcuts on Options page
        key = event.keysym
        if key in ('1','2','3'):
            # if options page visible, emulate selection
            current = None
            # naive check: if OptionsPage is raised
            if isinstance(self.frames.get(OptionsPage), ttk.Frame):
                if key == '1':
                    self.selected_mode = 'text'; self.show_frame(StageTwoPage)
                elif key == '2':
                    self.selected_mode = 'v2t'; self.show_frame(StageTwoPage)
                elif key == '3':
                    self.selected_mode = 'v2v'; self.show_frame(StageTwoPage)
        elif key == 'Escape':
            # go back to options
            self.show_frame(OptionsPage)
        elif key == 'Return':
            # try to trigger primary action of current frame if available
            f = self.container.focus_get()
            try:
                # if StageTwoPage, trigger continue-style action
                if self.frames.get(StageTwoPage) and self.frames[StageTwoPage] == self.container.children.get(self.container.focus_get().winfo_parent()):
                    pass
            except Exception:
                pass


class SplashPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        lbl = ttk.Label(self, text='SMART GLASS\nLanguage Translation', anchor='center', justify='center', font=('Segoe UI', 24, 'bold'))
        lbl.pack(pady=60)
        desc = ttk.Label(self, text='An offline-friendly prototype\n(ASR -> Translate -> TTS)', font=('Segoe UI', 10))
        desc.pack(pady=10)
        start_btn = ttk.Button(self, text='Start', command=lambda: controller.show_frame(OptionsPage))
        start_btn.pack(pady=20)


class OptionsPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        ttk.Label(self, text='Choose Mode', font=('Segoe UI', 18)).pack(pady=20)
        btn1 = ttk.Button(self, text='1. Text → Text', width=30, style='Large.TButton', command=lambda: self._choose('text'))
        btn1.pack(pady=8)
        btn2 = ttk.Button(self, text='2. Voice → Text', width=30, style='Large.TButton', command=lambda: self._choose('v2t'))
        btn2.pack(pady=8)
        btn3 = ttk.Button(self, text='3. Voice → Voice', width=30, style='Large.TButton', command=lambda: self._choose('v2v'))
        btn3.pack(pady=8)
        back = ttk.Button(self, text='Back', command=lambda: controller.show_frame(SplashPage))
        back.pack(pady=20)

    def _choose(self, mode_key):
        # store selected mode and go to stage two (like AWT sequential stage)
        self.controller.selected_mode = mode_key
        # go to stage two and auto-show controls inline
        self.controller.show_frame(StageTwoPage)
        # immediately update inline controls
        try:
            st = self.controller.frames.get(StageTwoPage)
            if st:
                st.show_controls()
        except Exception:
            pass


class TextPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        top = ttk.Frame(self)
        top.pack(fill='x', pady=8)
        ttk.Button(top, text='Back', command=lambda: controller.show_frame(OptionsPage)).pack(side='left', padx=8)
        ttk.Label(top, text='Text → Text', font=('Segoe UI', 14)).pack(side='left', padx=10)

        mid = ttk.Frame(self)
        mid.pack(fill='x', pady=8)
        ttk.Label(mid, text='Source:').grid(row=0, column=0, padx=6, pady=6, sticky='e')
        self.src_cb = ttk.Combobox(mid, values=['en','hi','ta','fr','ar'], width=6)
        self.src_cb.set('en')
        self.src_cb.grid(row=0, column=1, padx=6, pady=6)
        ttk.Label(mid, text='Target:').grid(row=0, column=2, padx=6, pady=6, sticky='e')
        self.tgt_cb = ttk.Combobox(mid, values=['hi','ta','fr','ar','en'], width=6)
        self.tgt_cb.set('hi')
        self.tgt_cb.grid(row=0, column=3, padx=6, pady=6)

        ttk.Label(self, text='Enter text to translate:').pack(anchor='w', padx=8)
        self.input_txt = scrolledtext.ScrolledText(self, width=70, height=6)
        self.input_txt.pack(padx=8)

        btn_frame = ttk.Frame(self)
        btn_frame.pack(pady=8)
        ttk.Button(btn_frame, text='Translate', command=self.on_translate).pack(side='left', padx=6)
        ttk.Button(btn_frame, text='Speak Translated', command=self.on_speak).pack(side='left', padx=6)

        ttk.Label(self, text='Translated output:').pack(anchor='w', padx=8)
        self.out_lbl = scrolledtext.ScrolledText(self, width=70, height=6)
        self.out_lbl.pack(padx=8)

    def on_translate(self):
        src = self.src_cb.get()
        tgt = self.tgt_cb.get()
        text = self.input_txt.get('1.0', 'end').strip()
        self.out_lbl.delete('1.0', 'end')
        if not text:
            messagebox.showinfo('Info','Please enter text to translate')
            return
        # background work with UI status
        def _work():
            try:
                self.controller.set_status('Translating...')
                self.controller.start_progress()
                res = translate_text(text, src, tgt)
                self.out_lbl.insert('1.0', res)
            finally:
                self.controller.stop_progress()
                self.controller.set_status('Ready')

        threading.Thread(target=_work, daemon=True).start()

    def on_speak(self):
        tgt = self.tgt_cb.get()
        text = self.out_lbl.get('1.0', 'end').strip()
        if not text:
            messagebox.showinfo('Info','No translated text to speak')
            return
        def _work():
            try:
                self.controller.set_status('Synthesizing audio...')
                self.controller.start_progress()
                path = synthesize_gtts_to_file(text, tgt)
                if not path:
                    messagebox.showerror('Error','Failed to synthesize audio')
                    return
                # update UI with path and play button
                self.out_lbl.insert('end', f"\n\n[Audio saved to: {path}]")
                self.controller.set_status('Playing audio...')
                play_file(path)
            finally:
                self.controller.stop_progress()
                self.controller.set_status('Ready')

        threading.Thread(target=_work, daemon=True).start()


class StageTwoPage(ttk.Frame):
    """A single adaptable second-stage page that branches based on the selected mode.
    This version shows controls inline (no separate Continue click required)."""
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        top = ttk.Frame(self)
        top.pack(fill='x', pady=8)
        ttk.Button(top, text='Back', command=lambda: controller.show_frame(OptionsPage)).pack(side='left', padx=8)
        self.title_lbl = ttk.Label(top, text='Next Stage', font=('Segoe UI', 14))
        self.title_lbl.pack(side='left', padx=10)

        self.body = ttk.Frame(self)
        self.body.pack(fill='both', expand=True, padx=8, pady=8)

    def tkraise(self, aboveThis=None):
        # update content based on selected_mode then raise
        mode = getattr(self.controller, 'selected_mode', None)
        if mode == 'text':
            self.title_lbl.config(text='Text → Text')
        elif mode == 'v2t':
            self.title_lbl.config(text='Voice → Text')
        elif mode == 'v2v':
            self.title_lbl.config(text='Voice → Voice')
        else:
            self.title_lbl.config(text='Next Stage')
        self.show_controls()
        super().tkraise(aboveThis)

    def clear_body(self):
        for w in self.body.winfo_children():
            w.destroy()

    def show_controls(self):
        self.clear_body()
        mode = getattr(self.controller, 'selected_mode', None)
        if mode == 'text':
            ttk.Label(self.body, text='Enter text to translate:').pack(anchor='w')
            self.input_txt = scrolledtext.ScrolledText(self.body, width=70, height=6)
            self.input_txt.pack(pady=6)
            frm = ttk.Frame(self.body)
            frm.pack()
            ttk.Label(frm, text='Source:').grid(row=0, column=0, padx=4)
            src_cb = ttk.Combobox(frm, values=['en','hi','ta','fr','ar'], width=6)
            src_cb.set('en'); src_cb.grid(row=0, column=1, padx=4)
            ttk.Label(frm, text='Target:').grid(row=0, column=2, padx=4)
            tgt_cb = ttk.Combobox(frm, values=['hi','ta','fr','ar','en'], width=6)
            tgt_cb.set('hi'); tgt_cb.grid(row=0, column=3, padx=4)

            def do_translate():
                txt = self.input_txt.get('1.0','end').strip()
                if not txt:
                    return
                self.controller.set_status('Translating...'); self.controller.start_progress()
                def _t():
                    res = translate_text(txt, src_cb.get(), tgt_cb.get())
                    self.controller.stop_progress(); self.controller.set_status('Ready')
                    self.output = scrolledtext.ScrolledText(self.body, width=70, height=6)
                    self.output.pack(pady=6)
                    self.output.insert('1.0', res)
                    # synthesize and play
                    self.controller.set_status('Synthesizing audio...')
                    path = synthesize_gtts_to_file(res, tgt_cb.get())
                    if path:
                        self.output.insert('end', f"\n\n[Audio saved to: {path}]")
                        self.controller.set_status('Playing audio...')
                        play_file(path)
                        self.controller.set_status('Ready')
                threading.Thread(target=_t, daemon=True).start()

            ttk.Button(self.body, text='Translate & Speak', style='Large.TButton', command=do_translate).pack(pady=6)

        elif mode == 'v2t':
            ttk.Label(self.body, text='Press Record to capture 5s and recognize:').pack(anchor='w')
            out = scrolledtext.ScrolledText(self.body, width=70, height=8)
            out.pack(pady=6)

            def do_record():
                def _r():
                    self.controller.set_status('Recording...'); self.controller.start_progress()
                    aud = record_audio_bytes(duration=5)
                    self.controller.set_status('Recognizing...')
                    lang_map = {'en':'en-US','hi':'hi-IN','ta':'ta-IN','fr':'fr-FR','ar':'ar-SA'}
                    text = recognize_bytes_with_google(aud, lang=lang_map.get('en','en-US'))
                    out.delete('1.0','end'); out.insert('1.0', text)
                    self.controller.stop_progress(); self.controller.set_status('Ready')
                threading.Thread(target=_r, daemon=True).start()

            ttk.Button(self.body, text='Record 5s', style='Large.TButton', command=do_record).pack(pady=6)

        elif mode == 'v2v':
            ttk.Label(self.body, text='Record 5s and translate to chosen target:').pack(anchor='w')
            frm = ttk.Frame(self.body); frm.pack(pady=4)
            ttk.Label(frm, text='Target:').grid(row=0, column=0)
            tgt_cb = ttk.Combobox(frm, values=['hi','ta','fr','ar','en'], width=6); tgt_cb.set('hi'); tgt_cb.grid(row=0, column=1)
            out = scrolledtext.ScrolledText(self.body, width=70, height=8)
            out.pack(pady=6)

            def do_rv():
                def _rv():
                    self.controller.set_status('Recording...'); self.controller.start_progress()
                    aud = record_audio_bytes(duration=5)
                    self.controller.set_status('Recognizing...')
                    text = recognize_bytes_with_google(aud, lang='en-US')
                    if not text:
                        out.insert('1.0','[No speech recognized]')
                        self.controller.stop_progress(); self.controller.set_status('Ready'); return
                    self.controller.set_status('Translating...')
                    tr = translate_text(text, 'en', tgt_cb.get())
                    out.delete('1.0','end'); out.insert('1.0', tr)
                    self.controller.set_status('Synthesizing audio...')
                    path = synthesize_gtts_to_file(tr, tgt_cb.get())
                    if path:
                        out.insert('end', f"\n\n[Audio saved to: {path}]")
                        self.controller.set_status('Playing audio...')
                        play_file(path)
                    self.controller.stop_progress(); self.controller.set_status('Ready')
                threading.Thread(target=_rv, daemon=True).start()

            ttk.Button(self.body, text='Record & Translate', style='Large.TButton', command=do_rv).pack(pady=6)

        else:
            ttk.Label(self.body, text='No mode selected').pack()


class VoiceToTextPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        top = ttk.Frame(self)
        top.pack(fill='x', pady=8)
        ttk.Button(top, text='Back', command=lambda: controller.show_frame(OptionsPage)).pack(side='left', padx=8)
        ttk.Label(top, text='Voice → Text', font=('Segoe UI', 14)).pack(side='left', padx=10)

        self.lang_cb = ttk.Combobox(self, values=['en','hi','ta','fr','ar'], width=6)
        self.lang_cb.set('en')
        ttk.Label(self, text='Source language:').pack(anchor='w', padx=8)
        self.lang_cb.pack(padx=8)

        self.rec_btn = ttk.Button(self, text='Record 5s', command=self.on_record)
        self.rec_btn.pack(pady=8)
        ttk.Label(self, text='Recognized text:').pack(anchor='w', padx=8)
        self.out_txt = scrolledtext.ScrolledText(self, width=70, height=8)
        self.out_txt.pack(padx=8)

    def on_record(self):
        self.out_txt.delete('1.0','end')
        self.rec_btn.config(state='disabled')
        lang = self.lang_cb.get()
        def _rec():
            try:
                self.controller.set_status('Recording...')
                self.controller.start_progress()
                audio = record_audio_bytes(duration=5)
                self.controller.set_status('Recognizing...')
                lang_map = {'en':'en-US','hi':'hi-IN','ta':'ta-IN','fr':'fr-FR','ar':'ar-SA'}
                recog = recognize_bytes_with_google(audio, lang=lang_map.get(lang,'en-US'))
                self.out_txt.insert('1.0', recog)
            except Exception as e:
                self.out_txt.insert('1.0', f'Error: {e}')
            finally:
                self.rec_btn.config(state='normal')
                self.controller.stop_progress()
                self.controller.set_status('Ready')

        threading.Thread(target=_rec, daemon=True).start()


class VoiceToVoicePage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        top = ttk.Frame(self)
        top.pack(fill='x', pady=8)
        ttk.Button(top, text='Back', command=lambda: controller.show_frame(OptionsPage)).pack(side='left', padx=8)
        ttk.Label(top, text='Voice → Voice', font=('Segoe UI', 14)).pack(side='left', padx=10)

        frm = ttk.Frame(self)
        frm.pack(pady=6)
        ttk.Label(frm, text='Source:').grid(row=0,column=0,padx=6)
        self.src_cb = ttk.Combobox(frm, values=['en','hi','ta','fr','ar'], width=6)
        self.src_cb.set('en')
        self.src_cb.grid(row=0,column=1,padx=6)
        ttk.Label(frm, text='Target:').grid(row=0,column=2,padx=6)
        self.tgt_cb = ttk.Combobox(frm, values=['hi','ta','fr','ar','en'], width=6)
        self.tgt_cb.set('hi')
        self.tgt_cb.grid(row=0,column=3,padx=6)

        self.rec_btn = ttk.Button(self, text='Record & Translate (5s)', command=self.on_record)
        self.rec_btn.pack(pady=8)

        ttk.Label(self, text='Translated text:').pack(anchor='w', padx=8)
        self.out_txt = scrolledtext.ScrolledText(self, width=70, height=8)
        self.out_txt.pack(padx=8)

    def on_record(self):
        self.out_txt.delete('1.0','end')
        self.rec_btn.config(state='disabled')
        src = self.src_cb.get()
        tgt = self.tgt_cb.get()
        def _work():
            try:
                self.controller.set_status('Recording...')
                self.controller.start_progress()
                audio = record_audio_bytes(duration=5)
                self.controller.set_status('Recognizing...')
                lang_map = {'en':'en-US','hi':'hi-IN','ta':'ta-IN','fr':'fr-FR','ar':'ar-SA'}
                recognized = recognize_bytes_with_google(audio, lang=lang_map.get(src,'en-US'))
                if not recognized:
                    self.out_txt.insert('1.0','[No speech recognized]')
                    return
                self.controller.set_status('Translating...')
                translated = translate_text(recognized, src, tgt)
                self.out_txt.insert('1.0', translated)
                # synthesize to file and play
                self.controller.set_status('Synthesizing audio...')
                path = synthesize_gtts_to_file(translated, tgt)
                if path:
                    self.out_txt.insert('end', f"\n\n[Audio saved to: {path}]")
                    self.controller.set_status('Playing audio...')
                    play_file(path)
            except Exception as e:
                self.out_txt.insert('1.0', f'Error: {e}')
            finally:
                self.rec_btn.config(state='normal')
                self.controller.stop_progress()
                self.controller.set_status('Ready')

        threading.Thread(target=_work, daemon=True).start()


if __name__ == '__main__':
    app = SmartGlassGUI()
    app.mainloop()
