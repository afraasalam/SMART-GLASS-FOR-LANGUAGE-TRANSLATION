import os
import time
import tempfile
from deep_translator import GoogleTranslator
from gtts import gTTS
from playsound import playsound

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), 'output')
os.makedirs(OUTPUT_DIR, exist_ok=True)


def translate_text(text, src, tgt):
    try:
        return GoogleTranslator(source=src, target=tgt).translate(text)
    except Exception as e:
        return f"[translate error: {e}]"


def synthesize_gtts_to_file(text, lang='en'):
    try:
        ts = int(time.time() * 1000)
        fname = f"cli_tts_{lang}_{ts}.mp3"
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


def main():
    print('Simple CLI translator + TTS')
    src = input('Source language code (e.g. en): ').strip() or 'en'
    tgt = input('Target language code (e.g. hi): ').strip() or 'hi'
    text = input('Enter text to translate: ').strip()
    if not text:
        print('No text entered — exiting')
        return

    print('\nTranslating...')
    translated = translate_text(text, src, tgt)
    print('Translated:', translated)

    print('\nSynthesizing speech...')
    path = synthesize_gtts_to_file(translated, tgt)
    if path:
        print('Audio saved to:', path)
        print('Playing audio...')
        ok = play_file(path)
        if ok:
            print('Playback finished')
        else:
            print('Playback failed — try opening the file manually.')
    else:
        print('Failed to synthesize audio')


if __name__ == '__main__':
    main()
