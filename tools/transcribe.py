import glob, json, os, sys, site

# Make the pip-installed CUDA libraries visible to CTranslate2 on Windows.
for sp in site.getsitepackages():
    for d in glob.glob(os.path.join(sp, "nvidia", "*", "bin")):
        os.add_dll_directory(d)
        os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]

from faster_whisper import WhisperModel
from audio_load import load_audio

src, out = sys.argv[1], sys.argv[2]
try:
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    device = "cuda"
except Exception as e:
    print("GPU failed, using CPU:", e, flush=True)
    model = WhisperModel("large-v3", device="cpu", compute_type="int8")
    device = "cpu"

# A prompt full of fillers nudges Whisper to write them down instead of dropping them.
prompt = "Umm, so, uh, I was like, hmm, you know, uh, erm... Okay, um, let me, uh, think."
segments, info = model.transcribe(
    load_audio(src), language=None, word_timestamps=True, initial_prompt=prompt,
    vad_filter=False, condition_on_previous_text=False, beam_size=5,
)
words = []
text = []
for seg in segments:
    text.append(seg.text)
    for w in seg.words:
        words.append({"start": round(w.start, 3), "end": round(w.end, 3),
                      "word": w.word, "prob": round(w.probability, 3)})
    print(f"{seg.start:7.1f} {seg.text}", flush=True)
json.dump({"device": device, "language": info.language, "duration": info.duration,
           "text": "".join(text), "words": words}, open(out, "w", encoding="utf-8"), indent=1)
print("DONE", device, info.language, len(words), "words")
