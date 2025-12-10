import time
import os
import gui_smart_glass as gui

def main():
    text = "Hello"
    src = 'en'
    targets = ['hi','ta','ar','fr']
    print('Generating translated audio files for:', text)
    for tgt in targets:
        translated = gui.translate_text(text, src, tgt)
        path = gui.synthesize_gtts_to_file(translated, tgt)
        print(f'{tgt}: "{translated}" -> {path}')
    time.sleep(0.5)
    out = gui.OUTPUT_DIR
    print('Opening output folder:', out)
    try:
        if os.name == 'nt':
            os.startfile(out)
        else:
            import subprocess, shutil
            opener = shutil.which('xdg-open') or shutil.which('open')
            if opener:
                subprocess.Popen([opener, out])
    except Exception as e:
        print('Could not open output folder:', e)

if __name__ == '__main__':
    main()
